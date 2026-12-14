"""SS-033 authenticated package approval, audited PDF export and self-reported receipts."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import Response
from pydantic import BaseModel,ConfigDict,Field,SecretStr
from sqlalchemy import text
from sqlalchemy.orm import Session
from . import delivery,reports_api,a4_reports
from .config import get_settings
from .db import get_db
from .media_storage import PrivateStorage,StorageError
router=APIRouter(prefix="/evidence-cases/{case_id}/reports/{report_id}/packages",tags=["manual-delivery"])
class Input(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Prepare(Input):
    request_id:UUID
    expected_sha256:str=Field(pattern=r"^[0-9a-f]{64}$")
    expected_manifest_hash:str=Field(pattern=r"^[0-9a-f]{64}$")
    expected_case_revision:int=Field(gt=0,strict=True)
    recipient:str=Field(min_length=1,max_length=200)
class Expected(Input):
    expected_package_hash:str=Field(pattern=r"^[0-9a-f]{64}$")
class Approve(Expected):
    password:SecretStr=Field(min_length=1,max_length=256)
    consent:Literal[True]
class Revoke(Expected):
    approval_id:UUID
class Export(Revoke):
    request_id:UUID
class Receipt(Expected):
    request_id:UUID
    event_type:Literal["user_reported_submitted","user_reported_acknowledged","user_reported_failed"]
    external_reference:str|None=Field(default=None,max_length=200)
    note:str|None=Field(default=None,max_length=500)
def enabled():
    s=get_settings()
    if not s.ai_delivery_enabled or not s.ai_reports_enabled or not s.ai_evidence_enabled:raise HTTPException(503,"Manual package delivery disabled")
    return s
@router.post("")
def prepare(case_id:UUID,report_id:UUID,payload:Prepare,request:Request,db:Session=Depends(get_db)):
    enabled();a,w,c,sid=delivery.scope(db,request,case_id)
    return {"id":delivery.prepare(db,w,c,a,case_id,report_id,payload.model_dump(mode="json"))}
@router.get("")
def list_packages(case_id:UUID,report_id:UUID,request:Request,db:Session=Depends(get_db)):
    enabled();a,w,c,sid=delivery.scope(db,request,case_id)
    reports_api.report_record(db,w,c,case_id,report_id)
    rows=db.execute(text("""SELECT * FROM report_delivery_packages WHERE workspace_id=:w AND connection_id=:c AND case_id=:case
        AND report_id=:report AND actor_user_id=:a ORDER BY created_at DESC LIMIT 10"""),
        delivery.args(w,c,a,case_id,report_id)).mappings().all()
    return {"items":[delivery.read(db,dict(r),sid) for r in rows],"channel":"manual_export","official_delivery_available":False}
@router.post("/{ident}/approve")
def approve(case_id:UUID,report_id:UUID,ident:UUID,payload:Approve,request:Request,db:Session=Depends(get_db)):
    enabled();a,w,c,sid=delivery.scope(db,request,case_id)
    return {"approval_id":delivery.approve(db,w,c,a,sid,case_id,report_id,ident,payload.expected_package_hash,payload.password.get_secret_value(),request)}
@router.post("/{ident}/revoke")
def revoke(case_id:UUID,report_id:UUID,ident:UUID,payload:Revoke,request:Request,db:Session=Depends(get_db)):
    enabled();a,w,c,sid=delivery.scope(db,request,case_id)
    delivery.revoke(db,w,c,a,sid,case_id,report_id,ident,payload.expected_package_hash,payload.approval_id)
    return {"revoked":True}
@router.post("/{ident}/export")
def export(case_id:UUID,report_id:UUID,ident:UUID,payload:Export,request:Request,db:Session=Depends(get_db)):
    s=enabled();a,w,c,sid=delivery.scope(db,request,case_id)
    row,r=delivery.export_fence(db,w,c,a,sid,case_id,report_id,ident,payload.expected_package_hash,payload.approval_id)
    h=r["document_sha256"];key=r["document_storage_key"];size=r["document_size"]
    if not a4_reports.valid_report_key(key,w,c,report_id,h):raise HTTPException(409,"Report integrity failure")
    db.commit()
    try:raw=a4_reports.read_pdf(PrivateStorage(s),key,h,size)
    except StorageError:raise HTTPException(502,"Verified report unavailable") from None
    db.expire_all()
    if delivery.scope(db,request,case_id)!=(a,w,c,sid):raise HTTPException(409,"Session changed")
    row,r=delivery.export_fence(db,w,c,a,sid,case_id,report_id,ident,payload.expected_package_hash,payload.approval_id)
    if r["document_sha256"]!=h or r["document_size"]!=size:raise HTTPException(409,"Report changed")
    rid=delivery.export_receipt(db,row,payload.approval_id,payload.request_id);db.commit()
    return Response(raw,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="safesphere-package-{ident}.pdf"',
        "X-SafeSphere-Receipt":str(rid),"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})
@router.post("/{ident}/receipts")
def receipt(case_id:UUID,report_id:UUID,ident:UUID,payload:Receipt,request:Request,db:Session=Depends(get_db)):
    enabled();a,w,c,sid=delivery.scope(db,request,case_id)
    return {"id":delivery.record_receipt(db,w,c,a,case_id,report_id,ident,payload.model_dump(mode="json")),"externally_verified":False}
