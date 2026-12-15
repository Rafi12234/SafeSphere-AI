"""Authenticated synthetic trial control, separate from real case/report APIs."""
from typing import Literal
from uuid import UUID
from email.utils import make_msgid
from fastapi import APIRouter,Depends,HTTPException,Request,Response
from pydantic import BaseModel,ConfigDict,StrictBool,Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_db
from .facebook import _workspace_context,_require_origin
from . import trial_worker as worker,trial_report as reports,gemini_demo_transport as g
from .media_storage import storage_configured

router=APIRouter(prefix="/trial",tags=["synthetic-trial"])
class Start(BaseModel):
    model_config=ConfigDict(extra="forbid")
    confirm_unbilled_project:StrictBool
    confirm_synthetic_storage:StrictBool
    capture_job_id:UUID|None=None
class Review(BaseModel):
    model_config=ConfigDict(extra="forbid")
    action:Literal["approve","correct","reject"]
    sha:str=Field(pattern=r"^[0-9a-f]{64}$")
    note:str=Field(default="",max_length=4000)
class Send(BaseModel):
    model_config=ConfigDict(extra="forbid")
    sha:str=Field(pattern=r"^[0-9a-f]{64}$")
    recipient:str=Field(max_length=128)
    confirm:StrictBool

def scope(request,db,write=False):
    s=get_settings()
    if s.safesphere_profile!="hackathon":raise HTTPException(404,"Trial unavailable")
    if write:_require_origin(request,s)
    actor,w=_workspace_context(request,db,manage=True)
    return s,actor,w
def find(db,w,actor,ident,lock=False):
    row=db.execute(text("SELECT * FROM hackathon_trials WHERE id=:id AND workspace_id=:w AND actor_id=:a"+(" FOR UPDATE" if lock else "")),
        {"id":ident,"w":w,"a":actor}).mappings().one_or_none()
    if row is None:raise HTTPException(404,"Trial unavailable")
    return dict(row)
def public(row):
    return {k:row[k] for k in ("id","state","step","revision","review_note","approved_sha","approved_recipient","sent_at","error","available_at","created_at")} | {
        "synthetic_only":True,"capture_summary":row["capture_summary"],"items":[{k:x[k] for k in ("id","stage","text","synthetic","outcome","result","usage","model_version","sha","size") if k in x} for x in row["items"]],
        "report":{k:row["reports"][-1][k] for k in ("revision","sha","size")} if row["reports"] and row["state"] in ("review","approved","rejected","sending","sent","send_uncertain") else None}
@router.get("")
def latest(request:Request,db:Session=Depends(get_db)):
    s,a,w=scope(request,db)
    row=db.execute(text("SELECT * FROM hackathon_trials WHERE workspace_id=:w AND actor_id=:a ORDER BY created_at DESC,id DESC LIMIT 1"),{"w":w,"a":a}).mappings().one_or_none()
    return {"trial":public(row) if row else None,"mail_ready":reports.mail_ready(s),"recipient":reports.recipient(s) if reports.mail_ready(s) else None,"synthetic_only":True}
@router.post("",status_code=202)
def start(payload:Start,request:Request,db:Session=Depends(get_db)):
    s,a,w=scope(request,db,True)
    if not payload.confirm_unbilled_project or not payload.confirm_synthetic_storage:raise HTTPException(422,"Confirm unbilled project and synthetic private storage")
    try:ready=bool(g.keys(s)) and storage_configured(s)
    except g.Blocked:ready=False
    if not ready:raise HTTPException(503,"Gemini or Cloudinary credentials missing")
    db.execute(text("SELECT id FROM workspaces WHERE id=:w FOR UPDATE"),{"w":w})
    row=db.execute(text("""SELECT * FROM hackathon_trials WHERE workspace_id=:w AND state IN
        ('queued','working','review','approved','sending','send_uncertain','blocked') LIMIT 1"""),{"w":w}).mappings().one_or_none()
    if row:
        if row["actor_id"]!=a:raise HTTPException(409,"Another workspace operator owns an active trial")
        return public(row)
    if payload.capture_job_id is not None:
        allowed=db.execute(text("""SELECT EXISTS(SELECT 1 FROM comment_ingestion_jobs j JOIN social_connections c
            ON c.id=j.connection_id AND c.workspace_id=j.workspace_id WHERE j.id=:id AND j.workspace_id=:w
            AND j.execution_kind='preparation' AND j.sync_mode='history' AND NOT c.is_demo AND c.status='connected'
            AND c.encrypted_token IS NOT NULL AND c.retention_days IS NOT NULL AND c.capabilities->>'selected'='true')"""),
            {"id":payload.capture_job_id,"w":w}).scalar_one()
        if not allowed:raise HTTPException(409,"Select an authorized Page, approve retention and start history capture first")
    row=db.execute(text("INSERT INTO hackathon_trials(workspace_id,actor_id,capture_job_id,step) VALUES(:w,:a,:capture,:step) RETURNING *"),
        {"w":w,"a":a,"capture":payload.capture_job_id,"step":-2 if payload.capture_job_id else -1}).mappings().one()
    db.commit();return public(row)
@router.get("/{ident}/pdf")
def pdf(ident:UUID,request:Request,db:Session=Depends(get_db)):
    s,a,w=scope(request,db);row=find(db,w,a,ident)
    if row["state"] not in ("review","approved","rejected","sending","sent","send_uncertain"):raise HTTPException(409,"PDF not ready")
    db.commit()
    try:raw=worker.read_pdf(s,row)
    except Exception:raise HTTPException(502,"Verified PDF unavailable") from None
    current=find(db,w,a,ident)
    if current["revision"]!=row["revision"] or current["reports"]!=row["reports"]:raise HTTPException(409,"PDF changed")
    return Response(raw,media_type="application/pdf",headers={"Content-Disposition":'inline; filename="safesphere-trial.pdf"', "X-Content-Type-Options":"nosniff"})
@router.post("/{ident}/review")
def review(ident:UUID,payload:Review,request:Request,db:Session=Depends(get_db)):
    s,a,w=scope(request,db,True);row=find(db,w,a,ident,True)
    if row["state"] not in ("review","approved") or not row["reports"] or row["reports"][-1]["sha"]!=payload.sha:raise HTTPException(409,"Review the current PDF")
    params={"id":ident,"sha":payload.sha}
    if payload.action=="approve":
        if not reports.mail_ready(s):raise HTTPException(409,"Set demo email credentials first")
        params["recipient"]=reports.recipient(s)
        sql="state='approved',approved_sha=:sha,approved_recipient=:recipient,approved_at=now()"
    elif payload.action=="correct":
        if not payload.note.strip() or row["revision"]>=10:raise HTTPException(422,"Correction note required; revision limit 10")
        params["note"]=payload.note.strip()
        sql="state='queued',step=4,revision=revision+1,review_note=CAST(:note AS text),available_at=now(),approved_sha=NULL,approved_recipient=NULL,approved_at=NULL"
    else:sql="state='rejected',approved_sha=NULL,approved_recipient=NULL,approved_at=NULL"
    updated=db.execute(text("UPDATE hackathon_trials SET "+sql+",updated_at=now() WHERE id=:id RETURNING *"),params).mappings().one()
    db.commit();return public(updated)
@router.post("/{ident}/abandon")
def abandon(ident:UUID,request:Request,db:Session=Depends(get_db)):
    s,a,w=scope(request,db,True);row=find(db,w,a,ident,True)
    if row["state"] not in ("blocked","failed"):raise HTTPException(409,"Only blocked or failed trials may be abandoned")
    updated=db.execute(text("UPDATE hackathon_trials SET state='rejected',updated_at=now() WHERE id=:id RETURNING *"),{"id":ident}).mappings().one()
    db.commit();return public(updated)
@router.post("/{ident}/send")
def send(ident:UUID,payload:Send,request:Request,db:Session=Depends(get_db)):
    s,a,w=scope(request,db,True);row=find(db,w,a,ident)
    def approved(r):
        return (payload.confirm and reports.mail_ready(s) and r["state"]=="approved" and r["approved_sha"]==payload.sha
            and r["approved_recipient"]==payload.recipient==reports.recipient(s) and r["reports"][-1]["sha"]==payload.sha)
    if not approved(row):raise HTTPException(409,"Approve and explicitly confirm the exact PDF and test recipient")
    db.commit()
    try:raw=worker.read_pdf(s,row)
    except Exception:raise HTTPException(502,"Verified PDF unavailable") from None
    row=find(db,w,a,ident,True)
    if not approved(row):raise HTTPException(409,"Approval changed")
    mid=make_msgid(domain="safesphere.invalid")
    db.execute(text("UPDATE hackathon_trials SET state='sending',claimed_at=now(),message_id=:mid,updated_at=now() WHERE id=:id"),{"id":ident,"mid":mid})
    db.commit()
    try:reports.send(s,payload.recipient,raw,payload.sha,mid)
    except Exception:
        db.execute(text("UPDATE hackathon_trials SET state='send_uncertain',error='SMTP acceptance unknown; inspect test inbox, no automatic retry',updated_at=now() WHERE id=:id AND state='sending' AND message_id=:mid"),{"id":ident,"mid":mid})
        db.commit();raise HTTPException(502,"Email acceptance uncertain; inspect your inbox before any further action") from None
    row=db.execute(text("UPDATE hackathon_trials SET state='sent',sent_at=now(),updated_at=now() WHERE id=:id AND state='sending' AND message_id=:mid RETURNING *"),{"id":ident,"mid":mid}).mappings().one_or_none()
    db.commit()
    if row is None:raise HTTPException(409,"Email state requires review")
    return public(row)
