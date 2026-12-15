from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4
from app import trial_samples as s,trial_report as r
from app.trial_api import Start,Review,Send
from app.trial_worker import asset_key,pdf_key
from pydantic import ValidationError
import pytest

def test_synthetic_media_and_report():
    items,raw=s.new_items()
    assert [x["stage"] for x in items]==["text","image","gif","video"]
    for i,item in enumerate(items):
        assert s.descriptor_valid(item,i)
        if i:
            frames=s.frames_for(item,raw[item["id"]])
            assert len(frames)==(1 if i==1 else 2)
            with pytest.raises(ValueError):s.frames_for(item,raw[item["id"]]+b"x")
    row={"id":uuid4(),"revision":1,"items":[{**x,"outcome":"no_result_review_required"} for x in items],"review_note":"Test <review>"}
    pdf=r.render(row)
    assert pdf.startswith(b"%PDF-") and len(pdf)<r.MAX_PDF

def test_mail_is_self_addressed_and_exact(monkeypatch):
    from hashlib import sha256
    settings=SimpleNamespace(demo_email_address="fixture@gmail.com",demo_email_app_password="a"*16)
    pdf=b"%PDF-1.7 fixture";sha=sha256(pdf).hexdigest();seen=[]
    class SMTP:
        def __init__(self,host,port,**kw):assert (host,port)==("smtp.gmail.com",465)
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def login(self,address,password):assert address=="fixture@gmail.com" and password=="a"*16
        def send_message(self,msg,**kw):
            assert kw["to_addrs"]==["fixture@gmail.com"] and msg["To"]=="fixture@gmail.com"
            assert list(msg.iter_attachments())[0].get_payload(decode=True)==pdf
            seen.append(msg);return {}
    r.send(settings,"fixture@gmail.com",pdf,sha,"<fixture@safesphere.invalid>",smtp_factory=SMTP)
    assert len(seen)==1
    with pytest.raises(ValueError):r.send(settings,"other@gmail.com",pdf,sha,"<fixture@safesphere.invalid>",smtp_factory=SMTP)
    with pytest.raises(ValueError):r.send(settings,"fixture@gmail.com",pdf,"0"*64,"<fixture@safesphere.invalid>",smtp_factory=SMTP)

def test_requests_no_arbitrary_inputs_or_recipient_override():
    with pytest.raises(ValidationError):Start(confirm_unbilled_project=True,confirm_synthetic_storage=True,comments=["real"])
    with pytest.raises(ValidationError):Send(sha="a"*64,recipient="fixture@gmail.com",confirm="true")
    with pytest.raises(ValidationError):Review(action="approve",sha="bad")


@pytest.mark.skipif(__import__("os").getenv("SAFESPHERE_RUN_DB_TESTS")!="1",reason="Disposable PostgreSQL only")
def test_trial_database_review_and_delivery(monkeypatch):
    from sqlalchemy import text
    from sqlalchemy.orm import Session
    from app import trial_api,trial_worker
    from app.config import get_settings,apply_profile
    from app.db import get_engine
    from test_ingestion_integration import account,ORIGIN
    from hashlib import sha256
    settings=apply_profile(get_settings().model_copy(update={"safesphere_profile":"hackathon",
        "cloudinary_cloud_name":"fixture","cloudinary_api_key":"fixture","cloudinary_api_secret":"fixture",
        "gemini_api_key":"A"*32,"demo_email_address":"fixture@gmail.com","demo_email_app_password":"a"*16}))
    monkeypatch.setattr(trial_api,"get_settings",lambda:settings)
    engine=get_engine();client,w=account();outsider,_=account()
    class Store:
        def __init__(self):self.data={}
        def put_verified(self,key,source,sha,size,mime):
            data=source.read();assert len(data)==size and sha256(data).hexdigest()==sha
            self.data[key]=data
        def open_verified(self,key,sha,size,mime):
            data=self.data[key];assert len(data)==size and sha256(data).hexdigest()==sha
            return BytesIO(data)
    store=Store();factory=lambda s:store
    read=trial_worker.read_pdf
    monkeypatch.setattr(trial_worker,"read_pdf",lambda s,row,store_factory=factory:read(s,row,store_factory))
    calls=[]
    def analyzer(settings,item,index,raw):
        assert item["stage"]==s.SAMPLES[index][0] and (raw is not None)==(index>0)
        calls.append(index)
        return {"outcome":"no_result_review_required","result":None,"usage":{},"model_version":"gemini-fixture","response_id":"fixture"}
    def post(path,data):return client.post(path,json=data,headers={"Origin":ORIGIN})
    start=post("/trial",{"confirm_unbilled_project":True,"confirm_synthetic_storage":True})
    assert start.status_code==202,start.text
    ident=start.json()["id"];base="/trial/"+ident
    assert post("/trial",{"confirm_unbilled_project":True,"confirm_synthetic_storage":True}).json()["id"]==ident
    def tick():
        with Session(engine) as db:
            db.execute(text("UPDATE hackathon_trials SET available_at=now() WHERE id=:id"),{"id":ident});db.commit()
        assert trial_worker.process_one(engine,settings,store_factory=factory,analyzer=analyzer)
    for _ in range(6):tick()
    assert calls==[0,1,2,3]
    row=client.get("/trial").json()["trial"];assert row["state"]=="review"
    old=row["report"]["sha"]
    assert client.get(base+"/pdf").content.startswith(b"%PDF-")
    assert outsider.get(base+"/pdf").status_code==404
    assert post(base+"/send",{"sha":old,"recipient":"fixture@gmail.com","confirm":True}).status_code==409
    assert post(base+"/review",{"action":"approve","sha":old}).status_code==200
    assert post(base+"/review",{"action":"correct","sha":old,"note":"Human correction"}).status_code==200
    tick();row=client.get("/trial").json()["trial"];new=row["report"]["sha"]
    assert new!=old and row["revision"]==2 and row["state"]=="review"
    assert post(base+"/review",{"action":"approve","sha":old}).status_code==409
    assert post(base+"/review",{"action":"approve","sha":new}).status_code==200
    assert post(base+"/send",{"sha":new,"recipient":"other@gmail.com","confirm":True}).status_code==409
    assert post(base+"/send",{"sha":new,"recipient":"fixture@gmail.com","confirm":False}).status_code==409
    sent=[]
    def fake_send(s,address,pdf,sha,mid):
        assert address=="fixture@gmail.com" and sha256(pdf).hexdigest()==sha==new;sent.append(mid)
    monkeypatch.setattr(trial_api.reports,"send",fake_send)
    result=post(base+"/send",{"sha":new,"recipient":"fixture@gmail.com","confirm":True})
    assert result.status_code==200,result.text
    assert result.json()["state"]=="sent" and len(sent)==1
    assert post(base+"/send",{"sha":new,"recipient":"fixture@gmail.com","confirm":True}).status_code==409
    assert len(sent)==1
