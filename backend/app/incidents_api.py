"""SS-020/021 real incident review API, separate from demo scans."""
from typing import Annotated,Literal
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_db
from .facebook import _workspace_context
from .posts import _selected_connection
from .processing_queue import _authorized
from . import ai_incidents

router=APIRouter(prefix="/incidents",tags=["real-incidents"])
SessionDep=Annotated[Session,Depends(get_db)]
def scope(db,request,manage=False):
    actor,w=_workspace_context(request,db,manage=manage)
    conn=_selected_connection(db,w)
    if not _authorized(conn,w):
        raise HTTPException(404,"Authorized real Page required")
    return actor,w,conn.id

class ReviewInput(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    expected_version:int=Field(gt=0)
    state:Literal["triage","under_review","confirmed","dismissed","needs_context","resolved","reopened"]
    reason:str=Field(min_length=1,max_length=1000)

@router.get("")
def groups(request:Request,db:SessionDep,after:UUID|None=None,limit:int=Query(25,ge=1,le=25)):
    _,w,c=scope(db,request)
    if not get_settings().ai_incidents_enabled:
        return {"enabled":False,"groups":[],"next_after":None}
    rows,more=ai_incidents.page_groups(db,w,c,after,limit)
    return {"enabled":True,"groups":[dict(r) for r in rows],"next_after":rows[-1]["id"] if more else None,
        "coverage":"asynchronous_projection; evidence revalidated on read"}

def check_group(db,w,c,g):
    row=db.execute(text("SELECT id,category,review_state,review_version,current_count FROM ai_incident_groups WHERE id=:g AND workspace_id=:w AND connection_id=:c"),
        {"g":g,"w":w,"c":c}).mappings().one_or_none()
    if row is None:
        raise HTTPException(404,"Incident not found")
    return row

@router.get("/{group_id}")
def detail(group_id:UUID,request:Request,db:SessionDep,after:UUID|None=None,limit:int=Query(25,ge=1,le=25)):
    _,w,c=scope(db,request)
    if not get_settings().ai_incidents_enabled:
        raise HTTPException(503,"Incident review disabled")
    group=check_group(db,w,c,group_id)
    items,cursor=ai_incidents.evidence_page(db,w,c,group_id,after,limit)
    return {"group":dict(group),"evidence":items,"next_after":cursor}

@router.post("/{group_id}/review")
def review(group_id:UUID,payload:ReviewInput,request:Request,db:SessionDep):
    actor,w,c=scope(db,request,manage=True)
    if not get_settings().ai_incidents_enabled:
        raise HTTPException(503,"Incident review disabled")
    check_group(db,w,c,group_id)
    # Serialize against projection and selected-Page changes.
    db.execute(text("SELECT id FROM workspaces WHERE id=:w FOR UPDATE"),{"w":w})
    if _selected_connection(db,w).id!=c:
        raise HTTPException(409,"Selected Page changed")
    try:
        version=ai_incidents.review(db,w,c,group_id,actor,payload.expected_version,payload.state,payload.reason)
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from None
    return {"review_state":payload.state,"review_version":version}
