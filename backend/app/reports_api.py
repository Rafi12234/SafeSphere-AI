"""Manual report preview/download; no external delivery or approval for sending."""
from typing import Annotated,Literal
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from fastapi.responses import Response
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_db
from .incidents_api import scope
from . import a4_reports as reports,evidence
from .media_storage import StorageError
router=APIRouter(prefix="/evidence-cases/{case_id}/reports",tags=["A4"])
SessionDep=Annotated[Session,Depends(get_db)]
class CreateReport(BaseModel):
    model_config=ConfigDict(extra="forbid")
    request_id:UUID
    expected_revision:int=Field(gt=0,strict=True)
    language:Literal["bn","en"]="bn"
    legal_query:str=Field(default="",max_length=300)
    reviewer_note:str=Field(default="",max_length=2000)
    requested_action:str=Field(default="",max_length=1000)
def gated(request,db,manage=False):
    settings=get_settings()
    if not settings.ai_evidence_enabled or not settings.ai_a4_reports_enabled:
        raise HTTPException(503,"Real report generation disabled")
    return settings,*scope(db,request,manage=manage)
def case_exists(db,w,c,case):
    if evidence.case_row(db,w,c,case) is None: raise HTTPException(404,"Case not found")
@router.post("",status_code=201)
def create(case_id:UUID,payload:CreateReport,request:Request,db:SessionDep):
    settings,actor,w,c=gated(request,db,True)
    case_exists(db,w,c,case_id)
    try: return reports.create(db,w,c,case_id,actor,payload.model_dump(mode="json"),settings)
    except ValueError as exc: raise HTTPException(409,str(exc)) from None
@router.get("")
def list_versions(case_id:UUID,request:Request,db:SessionDep,before:int|None=Query(None,gt=0)):
    _,_,w,c=gated(request,db);case_exists(db,w,c,case_id)
    rows=db.execute(text("""SELECT id,version_number,status,render_state,document_sha256,manifest_sha256,created_at,retention_until
        FROM report_versions WHERE case_id=:case AND workspace_id=:w AND connection_id=:c
        AND (CAST(:before AS integer) IS NULL OR version_number<CAST(:before AS integer))
        ORDER BY version_number DESC LIMIT 26"""),{"case":case_id,"w":w,"c":c,"before":before}).mappings().all()
    return {"reports":[dict(x) for x in rows[:25]],"next_before":rows[24]["version_number"] if len(rows)>25 else None}
def checked(db,w,c,case,ident):
    r=reports.row(db,w,c,case,ident)
    if not r: raise HTTPException(404,"Report not found")
    if not reports.retained(db,w,c,case,r): raise HTTPException(409,"Report retention or integrity unavailable")
    return r
@router.get("/{report_id}")
def detail(case_id:UUID,report_id:UUID,request:Request,db:SessionDep):
    _,actor,w,c=gated(request,db);r=checked(db,w,c,case_id,report_id)
    evidence.audit(db,w,actor,"report_viewed",case_id,report_id=str(report_id));db.commit()
    return {k:r[k] for k in ("id","version_number","status","render_state","document_sha256","manifest_sha256","report_manifest","retention_until")}
@router.get("/{report_id}/pdf")
def pdf(case_id:UUID,report_id:UUID,request:Request,db:SessionDep):
    settings,actor,w,c=gated(request,db);r=checked(db,w,c,case_id,report_id)
    if r["render_state"]!="ready": raise HTTPException(409,"Report PDF not ready")
    record=dict(r);db.rollback()
    try: data=reports.read_pdf(settings,w,c,case_id,record)
    except (ValueError,StorageError): raise HTTPException(502,"Report PDF integrity unavailable") from None
    evidence.lock_scope(db,w,c);r=checked(db,w,c,case_id,report_id)
    if r["document_sha256"]!=record["document_sha256"]: raise HTTPException(409,"Report changed")
    evidence.audit(db,w,actor,"report_downloaded",case_id,report_id=str(report_id));db.commit()
    return Response(data,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="safesphere-report-{report_id}.pdf"'})
