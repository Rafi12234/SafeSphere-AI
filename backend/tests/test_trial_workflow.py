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
