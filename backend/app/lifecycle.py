"""Owner-controlled local data lifecycle. No Meta deletion or provider writes.

Deletion requests are durable and reviewable; no irreversible automatic purge
or arbitrary retention policy is activated by a migration.
"""
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from .auth import current_user, current_user_response
from .db import get_db
from .facebook import cancel_connection_jobs, _audit
from .models import SocialConnection, Workspace
from .security import verify_password

router = APIRouter(prefix="/lifecycle", tags=["data-lifecycle"])
SessionDep = Annotated[Session, Depends(get_db)]


class OwnerConfirmation(BaseModel):
    password: str = Field(min_length=1, max_length=1024)


class RetentionInput(OwnerConfirmation):
    days: int = Field(ge=1, le=365)


def owner_connection(request, db, connection_id, password=None):
    user = current_user(db, request)
    me = current_user_response(db, user)
    if me.role != "owner":
        raise HTTPException(403, "Workspace owner access required")
    if password is not None and not verify_password(password, user.password_hash):
        raise HTTPException(403, "Password confirmation failed")
    db.execute(select(Workspace).where(Workspace.id == me.workspace_id).with_for_update()).scalar_one()
    connection = db.scalar(select(SocialConnection).where(
        SocialConnection.id == connection_id, SocialConnection.workspace_id == me.workspace_id,
        SocialConnection.is_demo.is_(False)))
    if connection is None:
        raise HTTPException(404, "Connection not found")
    return user, me.workspace_id, connection


@router.put("/connections/{connection_id}/retention")
def configure_retention(connection_id: UUID, payload: RetentionInput, request: Request, db: SessionDep):
    user, workspace, conn = owner_connection(request, db, connection_id, payload.password)
    conn.retention_days = payload.days
    _audit(db, workspace, user.id, "privacy.retention_configured", conn.id)
    db.commit()
    return {"days": payload.days, "automatic_purge": False}


@router.get("/connections/{connection_id}")
def lifecycle_status(connection_id: UUID, request: Request, db: SessionDep):
    _, workspace, conn = owner_connection(request, db, connection_id)
    params = {"w": workspace, "c": conn.id}
    row = db.execute(text("""
        SELECT count(*) AS stored_comments,
         count(*) FILTER (WHERE :days IS NOT NULL AND coalesce(last_seen_at,captured_at,created_at)
            < now() - make_interval(days=>CAST(:days AS integer))) AS retention_review_due
        FROM social_comments WHERE workspace_id=:w AND connection_id=:c AND NOT is_demo
    """), {**params, "days": conn.retention_days}).mappings().one()
    requests = db.execute(text("""SELECT id,status,created_at,completed_at FROM data_deletion_requests
        WHERE workspace_id=:w AND connection_id=:c ORDER BY created_at DESC LIMIT 20"""), params).mappings().all()
    return {"retention_days": conn.retention_days, "automatic_purge": False,
            "stored_comments": row["stored_comments"], "retention_review_due": row["retention_review_due"],
            "requests": [dict(r) for r in requests]}


@router.post("/connections/{connection_id}/deletion-requests", status_code=202)
def request_deletion(connection_id: UUID, payload: OwnerConfirmation, request: Request, db: SessionDep):
    user, workspace, conn = owner_connection(request, db, connection_id, payload.password)
    now = datetime.now(timezone.utc)
    cancel_connection_jobs(db, workspace, conn.id, now)
    conn.status = "disconnected"
    conn.encrypted_token = None
    conn.granted_scopes = []
    conn.capabilities = {"selected": False}
    conn.updated_at = now
    params = {"w": workspace, "c": conn.id, "u": user.id}
    existing = db.execute(text("""SELECT id FROM data_deletion_requests WHERE connection_id=:c
        AND workspace_id=:w AND status='pending_review'"""), params).scalar_one_or_none()
    ident = existing or db.execute(text("""INSERT INTO data_deletion_requests(workspace_id,connection_id,requested_by)
        VALUES (:w,:c,:u) RETURNING id"""), params).scalar_one()
    _audit(db, workspace, user.id, "privacy.deletion_requested", conn.id)
    db.commit()
    return {"id": str(ident), "status": "pending_review", "local_access_revoked": True,
            "data_deleted": False, "provider_revoked": False}
