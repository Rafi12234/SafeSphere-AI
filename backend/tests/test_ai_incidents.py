"""Offline real-profile incident projection and human review tests."""
import os
from datetime import datetime,timezone
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4,UUID
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session
from cryptography.fernet import Fernet
from app import ai_incidents,incidents_api,evidence_api,reports_api,a4_reports
from app.ai_results import digest,commit_result
from app.ai_text import prepare_text_stage
from app.ai_costs import reserve_call,mark_submitted,settle_usage
from app.comment_versions import persist_page
from app.batch_boundary import insert_batch
from app.processing_queue import claim_task
from app.run_orchestrator import reconcile_run
from app.config import get_settings
from app.db import get_engine
from app.models import CommentIngestionJob,SocialPost
from test_ingestion_integration import account,fixture_page,ORIGIN
from test_ai_results import output

def test_group_scope_unknown_and_week():
    w,c,a,x,y=uuid4(),uuid4(),uuid4(),uuid4(),uuid4()
    stamp=datetime(2026,12,12,tzinfo=timezone.utc)
    key=lambda comment,author,category="harassment",scope=w:ai_incidents.group_identity(scope,c,comment,author,category,stamp)[0]
    assert key(x,a)==key(y,a)
    assert key(x,None)!=key(y,None)
    assert key(x,a,"uncertain")!=key(y,a,"uncertain")
    assert key(x,a,scope=uuid4())!=key(x,a)

@pytest.mark.skipif(os.getenv("SAFESPHERE_RUN_DB_TESTS")!="1",reason="Disposable PostgreSQL required")
def test_incident_groups_current_receipts_and_review(monkeypatch):
    url=urlsplit(os.environ["DATABASE_URL"])
    assert url.hostname in ("localhost","127.0.0.1") and url.username=="safesphere_ci"
    settings=get_settings().model_copy(update={"facebook_token_encryption_key":Fernet.generate_key().decode(),"ai_incidents_enabled":True,"ai_evidence_enabled":True,"ai_a4_reports_enabled":True})
    monkeypatch.setattr(incidents_api,"get_settings",lambda:settings)
    monkeypatch.setattr(evidence_api,"get_settings",lambda:settings)
    monkeypatch.setattr(reports_api,"get_settings",lambda:settings)
    client,w=account();other,ow=account()
    c,p=fixture_page(w,settings);p2=uuid4()
    engine=get_engine();now=datetime.now(timezone.utc)
    with Session(engine) as db:
        db.execute(text("UPDATE social_connections SET retention_days=7 WHERE id=:c"),{"c":c});db.commit()
    try:
        with Session(engine) as db:
            db.add(SocialPost(id=p2,workspace_id=w,connection_id=c,provider_post_id="fixture-second-"+uuid4().hex,is_demo=False))
            db.flush()
            model=db.execute(text("""INSERT INTO model_registry(provider,model_id,revision,stage,capability_key,
                verification_source,verified_at,enabled) VALUES('ci-fixture',:name,'1','text',:key,'synthetic only',now(),true)
                RETURNING id"""),{"name":str(uuid4()),"key":digest("incident-fixture")}).scalar_one()
            price=db.execute(text("""INSERT INTO ai_price_catalog(model_revision_id,mode,currency,rates,markup_eligible,
                source,effective_at,verified_at) VALUES(:m,'online','USD','{"input_tokens":"0.01"}',true,
                'synthetic only',now(),now()) RETURNING id"""),{"m":model}).scalar_one()
            db.execute(text("INSERT INTO ai_workspace_budgets(workspace_id,cap_usd,approved_at) VALUES(:w,10,now())"),{"w":w})
            db.commit()
        def analyze(post,records):
            with Session(engine) as db:
                members=persist_page(db,SimpleNamespace(workspace_id=w,connection_id=c,post_id=post),records,now).members
                job=CommentIngestionJob(workspace_id=w,connection_id=c,post_id=post,execution_kind="analysis",
                    sync_mode="history",status="awaiting_analysis",pages_fetched=1)
                db.add(job);db.flush();j=job.id
                args={"w":w,"c":c,"p":post,"j":j,"m":model,"key":digest("fixture")}
                db.execute(text("""INSERT INTO analysis_runs(job_id,workspace_id,connection_id,post_id,profile,
                    configuration_key,status,budget_approved) VALUES(:j,:w,:c,:p,'real',:key,'active',true)"""),args)
                db.execute(text("""INSERT INTO analysis_run_models(job_id,stage,model_revision_id,prompt_key,policy_key,extractor_key)
                    VALUES(:j,'text',:m,:key,:key,:key)"""),args)
                db.execute(text("""INSERT INTO ai_run_budgets(job_id,workspace_id,connection_id,post_id,cap_usd,approved_at)
                    VALUES(:j,:w,:c,:p,10,now())"""),args)
                insert_batch(db,job,members,now,lane="history",page_number=1)
                db.commit()
            for _ in members:
                task=claim_task(engine,"text",workspace_id=w,job_id=j,real_only=True)
                ident,prepared=prepare_text_stage(engine,task["id"],task["lease_owner"])
                rid=reserve_call(engine,ident,task["lease_owner"],price_id=price,max_units={"input_tokens":10})
                assert mark_submitted(engine,ident,task["lease_owner"],rid)
                event=settle_usage(engine,w,rid,provider_request_id=str(uuid4()),actual_units={"input_tokens":5})
                value=output(ident.comment_id,ident.content_version,primary_label="harassment",labels=["harassment"],
                    severity="medium",requires_review=True,target_type="individual",speech_context="direct_abuse",
                    evidence_spans=[{"start":0,"end":len(prepared.text),"quote":prepared.text}])
                assert commit_result(engine,ident,task["lease_owner"],value,cost_event_id=event)
            assert reconcile_run(engine,j)==1
            return members
        def record(key,author=None):
            return {"id":key,"message":"Synthetic hostile fixture","author_name":"Same name","author_provider_id":author}
        m1=analyze(p,[record("a","author-1"),record("b","author-2"),record("c")])
        m2=analyze(p2,[record("d","author-1"),record("e")])
        for _ in range(5):
            assert ai_incidents.process_one(engine,workspace_id=w)
        assert not ai_incidents.process_one(engine,workspace_id=w)
        data=client.get("/incidents").json()
        assert sorted(g["current_count"] for g in data["groups"])==[1,1,1,2]
        group=next(g for g in data["groups"] if g["current_count"]==2)
        g=group["id"]
        assert other.get(f"/incidents/{g}").status_code==404
        detail=client.get(f"/incidents/{g}").json()
        assert len(detail["evidence"])==2 and {e["post_id"] for e in detail["evidence"]}=={str(p),str(p2)}
        assert all(e["status"]=="current" for e in detail["evidence"])
        body={"expected_version":group["review_version"],"state":"under_review","reason":"Inspect exact fixture evidence"}
        reviewed=client.post(f"/incidents/{g}/review",json=body,headers={"Origin":ORIGIN})
        assert reviewed.status_code==200,reviewed.text
        assert client.post(f"/incidents/{g}/review",json=body,headers={"Origin":ORIGIN}).status_code==409
        confirmed=client.post(f"/incidents/{g}/review",json={"expected_version":reviewed.json()["review_version"],
            "state":"confirmed","reason":"Human fixture review"},headers={"Origin":ORIGIN})
        assert confirmed.status_code==200
        request={"request_id":str(uuid4()),"group_id":g,"expected_version":confirmed.json()["review_version"],
            "title":"Selected synthetic evidence","items":[{k:e[k] for k in ("comment_id","content_version","result_id")} for e in detail["evidence"]]}
        created=client.post("/evidence-cases",json=request,headers={"Origin":ORIGIN})
        assert created.status_code==200,created.text
        case=created.json()["id"]
        assert client.post("/evidence-cases",json=request,headers={"Origin":ORIGIN}).json()["id"]==case
        assert other.get("/evidence-cases/"+case).status_code==404
        snapshot=client.get("/evidence-cases/"+case).json()
        assert len(snapshot["items"])==2
        assert all(i["sha256"]==digest(i["manifest"]) for i in snapshot["items"])
        from io import BytesIO
        class FakeStore:
            objects={}
            def __init__(self,settings): pass
            def put_verified(self,key,stream,sha,size,mime): self.objects[key]=stream.read()
            def open_verified(self,key,sha,size,mime): return BytesIO(self.objects[key])
        monkeypatch.setattr(a4_reports,"PrivateStorage",FakeStore)
        monkeypatch.setattr(a4_reports,"storage_configured",lambda _:True)
        monkeypatch.setattr(a4_reports,"render_pdf",lambda *args:b"%PDF-fixture\n%%EOF")
        report_body={"request_id":str(uuid4()),"expected_revision":snapshot["case"]["revision"],"reviewer_note":"বাংলা fixture"}
        response=client.post("/evidence-cases/"+case+"/reports",json=report_body,headers={"Origin":ORIGIN})
        assert response.status_code==201,response.text
        report=response.json()["id"]
        assert response.json()["render_state"]=="ready"
        assert client.post("/evidence-cases/"+case+"/reports",json=report_body,headers={"Origin":ORIGIN}).json()["id"]==report
        endpoint="/evidence-cases/"+case+"/reports/"+report
        assert other.get(endpoint).status_code==404
        assert client.get(endpoint+"/pdf").content==b"%PDF-fixture\n%%EOF"
        assert client.get(endpoint).json()["report_manifest"]["legal"]["status"].startswith("abstain")
        second=client.post("/evidence-cases/"+case+"/reports",json={**report_body,"request_id":str(uuid4())},headers={"Origin":ORIGIN})
        assert second.status_code==201,second.text
        assert client.get(endpoint).json()["status"]=="superseded"
        # Duplicate queue delivery is idempotent; source edit invalidates the current evidence.
        comment=UUID(detail["evidence"][0]["comment_id"])
        with Session(engine) as db:
            db.execute(text("""INSERT INTO ai_incident_queue(comment_id,workspace_id,connection_id,post_id)
                SELECT comment_id,workspace_id,connection_id,post_id FROM ai_incident_members WHERE comment_id=:id"""),{"id":comment})
            db.commit()
        assert ai_incidents.process_one(engine,workspace_id=w)
        assert client.get(f"/incidents/{g}").json()["group"]["review_state"]=="confirmed"
        with Session(engine) as db:
            source=db.execute(text("SELECT post_id,provider_comment_id FROM social_comments WHERE id=:id"),{"id":comment}).one()
            persist_page(db,SimpleNamespace(workspace_id=w,connection_id=c,post_id=source.post_id),
                [{"id":source.provider_comment_id,"message":"edited"}],now)
            db.commit()
        assert any(e["status"]=="stale" for e in client.get(f"/incidents/{g}").json()["evidence"])
        assert ai_incidents.process_one(engine,workspace_id=w)
        after=client.get(f"/incidents/{g}").json()["group"]
        assert after["current_count"]==1 and after["review_state"]=="reopened"
        saved=client.get("/evidence-cases/"+case).json()["items"]
        assert any(not i["source_current"] for i in saved)
        assert [i["sha256"] for i in saved]==[i["sha256"] for i in snapshot["items"]]
    finally:
        client.close();other.close()
