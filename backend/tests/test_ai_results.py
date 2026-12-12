"""SS-012 contract tests; no actual model or production analysis."""
import os
from uuid import uuid4
from datetime import datetime,timezone
from types import SimpleNamespace
from urllib.parse import urlsplit
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text,select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.ai_results import StageOutput,prepare_stage,commit_result,reuse_result,current_results,digest
from app.processing_queue import claim_task,settle_task
from app.run_orchestrator import reconcile_run
from app.batch_boundary import insert_batch
from app.comment_versions import persist_page
from app.config import get_settings
from app.db import get_engine
from app.models import CommentIngestionJob,SocialComment
from test_ingestion_integration import account,fixture_page

def output(comment,version,stage="text",**changes):
    return {"comment_id":str(comment),"content_version":version,"stage":stage,"language":"bn",
            "primary_label":"safe","labels":["safe"],"severity":"none","explanation":"Synthetic contract fixture",
            "coverage":"complete","requires_review":False,**changes}

def test_strict_stage_output():
    comment=uuid4()
    assert StageOutput.model_validate(output(comment,1)).coverage=="complete"
    for changes in ({"unknown":True},{"content_version":"1"},{"comment_id":"bad"},{"coverage":"partial"},
                    {"labels":["safe","safe"]},{"primary_label":"threat"},{"severity":"critical"},
                    {"primary_label":"uncertain","labels":["uncertain"]}):
        with pytest.raises(ValueError):
            StageOutput.model_validate(output(comment,1,**changes))
    assert digest({"a":1,"b":2})==digest({"b":2,"a":1})
    assert digest("a")!=digest("b")

@pytest.mark.skipif(os.getenv("SAFESPHERE_RUN_DB_TESTS")!="1",reason="Disposable CI database required")
def test_real_result_scope_reuse_fences_and_barrier():
    url=urlsplit(os.environ["DATABASE_URL"])
    assert url.hostname in ("localhost","127.0.0.1") and url.username=="safesphere_ci"
    settings=get_settings().model_copy(update={"facebook_token_encryption_key":Fernet.generate_key().decode()})
    client,w=account()
    other,ow=account()
    c,p=fixture_page(w,settings)
    engine=get_engine()
    now=datetime.now(timezone.utc)
    with Session(engine) as db:
        model=db.execute(text("""INSERT INTO model_registry(provider,model_id,revision,stage,capability_key,
            verification_source,verified_at,enabled) VALUES('ci-fixture',:model,'1','text',:hash,
            'disposable contract fixture, not a real provider',now(),true) RETURNING id"""),
            {"model":str(uuid4()),"hash":digest("capability")}).scalar_one()
        members=persist_page(db,SimpleNamespace(workspace_id=w,connection_id=c,post_id=p),
                             [{"id":"ai-test","message":"সুন্দর দিন"}],now).members
        comment,version,_=members[0]
        db.commit()
    def run(members,profile="real",policy="policy"):
        with Session(engine) as db:
            job=CommentIngestionJob(workspace_id=w,connection_id=c,post_id=p,
                execution_kind="analysis",sync_mode="history",status="awaiting_analysis",pages_fetched=1)
            db.add(job);db.flush()
            db.execute(text("""INSERT INTO analysis_runs(job_id,workspace_id,connection_id,post_id,profile,
                configuration_key,status,budget_approved) VALUES(:j,:w,:c,:p,:profile,:key,'active',true)"""),
                {"j":job.id,"w":w,"c":c,"p":p,"profile":profile,"key":digest("config")})
            db.execute(text("""INSERT INTO analysis_run_models(job_id,stage,model_revision_id,prompt_key,policy_key,extractor_key)
                VALUES(:j,'text',:model,:prompt,:policy,:extractor)"""),
                {"j":job.id,"model":model,"prompt":digest("prompt"),"policy":digest(policy),"extractor":digest("extractor")})
            batch=insert_batch(db,job,members,now,lane="history",page_number=1)
            ident=job.id;db.commit()
            return ident,batch
    def claimed():
        task=claim_task(engine,"text",workspace_id=w,real_only=True)
        assert task is not None
        return task
    def prepare(task,context="context"):
        return prepare_stage(engine,task["id"],task["lease_owner"],input_hash=digest("prepared"),context_hash=digest(context))
    def view(job,workspace=w):
        with Session(engine) as db:
            return current_results(db,workspace,c,p,job,comment)
    def bare_writer(db,row):
        db.execute(text("""UPDATE analysis_batch_stages SET status='succeeded' WHERE batch_id=:batch_id
            AND comment_id=:comment_id AND content_version=:content_version AND stage=:pool"""),row)
    j,b=run(members)
    assert reconcile_run(engine,j)==0
    assert claim_task(engine,"text",workspace_id=w,synthetic_only=True) is None
    task=claimed();identity=prepare(task)
    assert identity and prepare_stage(engine,task["id"],"wrong",input_hash=digest("prepared"),context_hash=digest("context")) is None
    assert not reuse_result(engine,identity,task["lease_owner"])
    with pytest.raises(ValueError,match="matching result receipt"):
        settle_task(engine,task["id"],task["lease_owner"],success=True,writer=bare_writer)
    with pytest.raises(ValueError,match="Mismatched"):
        commit_result(engine,identity,task["lease_owner"],output(uuid4(),version))
    assert commit_result(engine,identity,task["lease_owner"],output(comment,version))
    assert not commit_result(engine,identity,task["lease_owner"],output(comment,version))
    assert view(j)[0]["payload"]["primary_label"]=="safe"
    assert view(j,ow)==[]
    assert reconcile_run(engine,j)==1
    with Session(engine) as db:
        assert db.get(CommentIngestionJob,j).status=="completed"
        with pytest.raises(IntegrityError):
            db.execute(text("UPDATE ai_stage_results SET payload='{}' WHERE comment_id=:id"),{"id":comment})
        db.rollback()
    j2,_=run(members)
    task=claimed();identity2=prepare(task)
    assert identity2.reuse_key==identity.reuse_key
    assert reuse_result(engine,identity2,task["lease_owner"])
    assert view(j2)[0]["reused"] is True
    assert reconcile_run(engine,j2)==1
    j3,_=run(members,policy="changed")
    task=claimed();identity3=prepare(task)
    assert identity3.reuse_key!=identity.reuse_key
    assert not reuse_result(engine,identity3,task["lease_owner"])
    # Edit between claim and completion: old result cannot become current.
    with Session(engine) as db:
        newer=persist_page(db,SimpleNamespace(workspace_id=w,connection_id=c,post_id=p),
                           [{"id":"ai-test","message":"edited"}],now).members
        db.commit()
    assert not commit_result(engine,identity3,task["lease_owner"],output(comment,version))
    assert view(j)==[] and view(j2)==[] and view(j3)==[]
    assert reconcile_run(engine,j3)==1
    j4,_=run(newer)
    task=claimed();identity4=prepare(task)
    assert identity4.content_version==version+1
    partial=output(comment,version+1,primary_label="uncertain",labels=["uncertain"],
                   severity="low",coverage="partial",requires_review=True)
    assert commit_result(engine,identity4,task["lease_owner"],partial)
    assert reconcile_run(engine,j4)==1
    j5,_=run(newer)
    task=claimed();identity5=prepare(task)
    assert not reuse_result(engine,identity5,task["lease_owner"])
    assert commit_result(engine,identity5,task["lease_owner"],output(comment,version+1))
    assert reconcile_run(engine,j5)==1
    client.close();other.close()
