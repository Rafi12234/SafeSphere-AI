"""SS-026 scoped report request, job status, immutable version and verified download."""
from datetime import date
from typing import Annotated,Literal
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Request,Query
from fastapi.responses import Response
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from .db import get_db
from .config import get_settings
from .incidents_api import scope
from . import evidence,a4_reports
from .ai_results import digest
from .media_storage import PrivateStorage,StorageError
router=APIRouter(prefix="/evidence-cases",tags=["reports"])
SessionDep=Annotated[Session,Depends(get_db)]
class ReportInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    request_id:UUID
    expected_revision:int=Field(gt=0,strict=True)
    evidence_ids:list[UUID]=Field(min_length=1,max_length=10)
    as_of:date
    language:Literal["bn","en"]="bn"
    query:str=Field(default="",max_length=300)
    review_note:str=Field(min_length=1,max_length=2000)
    requested_action:str=Field(min_length=1,max_length=1000)
    mode:Literal["local","ai"]="local"
    max_charge_usd:str=Field(default="0",max_length=26)

def enabled():
    s=get_settings()
    if not s.ai_evidence_enabled or not s.ai_reports_enabled:raise HTTPException(503,"Real reports disabled")
    return s

def case_scope(db,request,case,manage=False):
    actor,w,c=scope(db,request,manage=manage)
    if not evidence.case_row(db,w,c,case):raise HTTPException(404,"Case not found")
    return actor,w,c

@router.post("/{case_id}/reports")
def create(case_id:UUID,payload:ReportInput,request:Request,db:SessionDep):
    settings=enabled();actor,w,c=case_scope(db,request,case_id,True)
    try:ident=a4_reports.enqueue(db,w,c,actor,case_id,payload.model_dump(mode="json"),settings)
    except ValueError as exc:raise HTTPException(409,str(exc)) from None
    return {"job_id":ident}
@router.get("/{case_id}/reports")
def reports(case_id:UUID,request:Request,db:SessionDep,before:int|None=Query(None,ge=1),limit:int=Query(10,ge=1,le=25)):
    enabled();_,w,c=case_scope(db,request,case_id)
    p={"case":case_id,"w":w,"c":c,"before":before,"limit":limit+1}
    versions=db.execute(text("""SELECT id,version_number,status,document_sha256,manifest_hash,created_at,retention_until
        FROM report_versions WHERE case_id=:case AND workspace_id=:w AND connection_id=:c
        AND (CAST(:before AS integer) IS NULL OR version_number<:before) ORDER BY version_number DESC LIMIT :limit"""),p).mappings().all()
    jobs=db.execute(text("""SELECT id,status,mode,error_code,report_id,created_at FROM a4_report_jobs
        WHERE case_id=:case AND workspace_id=:w AND connection_id=:c ORDER BY created_at DESC,id LIMIT 25"""),p).mappings().all()
    return {"versions":[dict(r) for r in versions[:limit]],"jobs":[dict(j) for j in jobs],"next_before":versions[limit-1]["version_number"] if len(versions)>limit else None}

def report_record(db,w,c,case,ident):
    row=db.execute(text("""SELECT * FROM report_versions WHERE id=:id AND case_id=:case AND workspace_id=:w AND connection_id=:c"""),
        {"id":ident,"case":case,"w":w,"c":c}).mappings().one_or_none()
    if not row:raise HTTPException(404,"Report not found")
    if row["retention_until"]<=a4_reports.now() or digest(row["report_manifest"])!=row["manifest_hash"]:
        raise HTTPException(410,"Report retention or integrity failure")
    try:a4_reports.retained(db,w,c,case,row["report_manifest"])
    except ValueError as exc:raise HTTPException(409,str(exc)) from None
    return row

@router.get("/{case_id}/reports/{report_id}")
def detail(case_id:UUID,report_id:UUID,request:Request,db:SessionDep):
    enabled();actor,w,c=case_scope(db,request,case_id)
    row=report_record(db,w,c,case_id,report_id)
    evidence.audit(db,w,actor,"report_read",case_id,report_id=str(report_id));db.commit()
    return {"id":report_id,"version_number":row["version_number"],"status":row["status"],"sha256":row["document_sha256"],
        "manifest_hash":row["manifest_hash"],"manifest":row["report_manifest"]}

@router.get("/{case_id}/reports/{report_id}/pdf")
def pdf(case_id:UUID,report_id:UUID,request:Request,db:SessionDep):
    settings=enabled();actor,w,c=case_scope(db,request,case_id)
    row=report_record(db,w,c,case_id,report_id);hash=row["document_sha256"]
    if row["document_storage_key"]!=a4_reports.report_key(w,c,report_id,hash):raise HTTPException(404,"Report unavailable")
    key=row["document_storage_key"];size=row["document_size"]
    db.commit()
    try:raw=a4_reports.read_pdf(PrivateStorage(settings),key,hash,size)
    except StorageError:raise HTTPException(502,"Verified report unavailable") from None
    # Recheck scope and exact report after storage IO.
    evidence.lock_scope(db,w,c);report_record(db,w,c,case_id,report_id)
    evidence.audit(db,w,actor,"report_downloaded",case_id,report_id=str(report_id),sha256=hash);db.commit()
    return Response(raw,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="safesphere-{report_id}.pdf"',
        "Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})
