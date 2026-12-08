"""Tenant-scoped APIs for persistent real Facebook comment ingestion.

API requests enqueue work and return immediately; only the separately deployed
worker calls Meta repeatedly. GET comments uses UUID keyset pagination, never
OFFSET or an unbounded query. Existing fictional scan endpoints remain separate.
"""
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from .config import get_settings
from .comment_versions import sync_state
from .comments import attachment_for_view
from .db import get_db
from .facebook import _require_origin, _workspace_context
from .models import AuditLog, CommentIngestionJob, SocialComment, SocialPost, Workspace
from .posts import _selected_connection

router = APIRouter(prefix="/ingestion", tags=["comment-ingestion"])
SessionDep = Annotated[Session, Depends(get_db)]
ACTIVE_STATUSES = ("pending", "running", "retry")


class EnqueueInput(BaseModel):
    post_ids: list[UUID] = Field(min_length=1, max_length=25)


def _job_json(job: CommentIngestionJob) -> dict:
    return {
        "id": str(job.id),
        "post_id": str(job.post_id),
        "status": job.status,
        "pages_fetched": job.pages_fetched,
        "comments_fetched": job.comments_fetched,
        "comments_new": job.comments_new,
        "comments_changed": job.comments_changed,
        "comments_unchanged": job.comments_unchanged,
        "retry_count": job.retry_count,
        "last_error": job.last_error,
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }


@router.post("/jobs", status_code=202)
def enqueue_comment_ingestion(payload: EnqueueInput, request: Request, db: SessionDep):
    settings = get_settings()
    _require_origin(request, settings)
    user_id, workspace_id = _workspace_context(request, db, manage=True)
    if not settings.comment_ingestion_enabled:
        raise HTTPException(503, "Persistent comment ingestion is not enabled. Apply the migration and configure a background worker first.")
    if len(payload.post_ids) != len(set(payload.post_ids)):
        raise HTTPException(422, "Duplicate post IDs are not allowed")

    # Serialize enqueue with Page selection and concurrent enqueue requests
    # within one workspace; unique partial DB index provides a second guard.
    db.scalar(select(Workspace).where(Workspace.id == workspace_id).with_for_update())
    connection = _selected_connection(db, workspace_id)
    if connection is None or connection.status != "connected" or connection.is_demo or not connection.encrypted_token:
        raise HTTPException(409, "Connect and select a real Facebook Page first")

    posts = db.scalars(select(SocialPost).where(
        SocialPost.workspace_id == workspace_id,
        SocialPost.connection_id == connection.id,
        SocialPost.id.in_(payload.post_ids),
        SocialPost.is_demo.is_(False),
    )).all()
    if len(posts) != len(payload.post_ids):
        raise HTTPException(404, "Some selected posts are unavailable in this workspace")

    existing = db.scalars(select(CommentIngestionJob).where(
        CommentIngestionJob.workspace_id == workspace_id,
        CommentIngestionJob.post_id.in_(payload.post_ids),
        CommentIngestionJob.status.in_(ACTIVE_STATUSES),
    )).all()
    active = {row.post_id: row for row in existing}
    jobs = []
    created = []
    for post in posts:
        job = active.get(post.id)
        if job is None:
            job = CommentIngestionJob(
                workspace_id=workspace_id,
                connection_id=connection.id,
                post_id=post.id,
                created_by=user_id,
                status="pending",
            )
            db.add(job)
            created.append(job)
        jobs.append(job)
    db.flush()
    for job in created:
        sync_state(db, job, datetime.now(timezone.utc))
    db.add(AuditLog(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        event_type="facebook.comments_ingestion_queued",
        object_type="social_connection",
        object_id=connection.id,
        metadata_json={"post_count": len(posts)},
    ))
    db.commit()
    return {"jobs": [_job_json(job) for job in jobs]}


@router.get("/jobs")
def list_comment_ingestion_jobs(
    request: Request, db: SessionDep,
    limit: int = Query(default=50, ge=1, le=100),
):
    _, workspace_id = _workspace_context(request, db)
    if not get_settings().comment_ingestion_enabled:
        return {"enabled": False, "jobs": []}
    jobs = db.scalars(
        select(CommentIngestionJob)
        .where(CommentIngestionJob.workspace_id == workspace_id)
        .order_by(CommentIngestionJob.created_at.desc(), CommentIngestionJob.id.desc())
        .limit(limit)
    ).all()
    return {"enabled": True, "jobs": [_job_json(job) for job in jobs]}


@router.get("/jobs/{job_id}")
def get_comment_ingestion_job(job_id: UUID, request: Request, db: SessionDep):
    _, workspace_id = _workspace_context(request, db)
    if not get_settings().comment_ingestion_enabled:
        raise HTTPException(503, "Persistent ingestion is disabled")
    job = db.scalar(select(CommentIngestionJob).where(
        CommentIngestionJob.id == job_id,
        CommentIngestionJob.workspace_id == workspace_id,
    ))
    if job is None:
        raise HTTPException(404, "Ingestion job not found")
    return _job_json(job)


@router.get("/posts/{post_id}/comments")
def list_stored_comments(
    post_id: UUID, request: Request, db: SessionDep,
    limit: int = Query(default=50, ge=1, le=100),
    after_id: UUID | None = Query(default=None),
):
    _, workspace_id = _workspace_context(request, db)
    if not get_settings().comment_ingestion_enabled:
        return {"comments": [], "has_more": False, "next_after_id": None, "enabled": False}
    post = db.scalar(select(SocialPost.id).where(
        SocialPost.id == post_id,
        SocialPost.workspace_id == workspace_id,
        SocialPost.is_demo.is_(False),
    ))
    if post is None:
        raise HTTPException(404, "Post not found in this workspace")

    criteria = [
        SocialComment.workspace_id == workspace_id,
        SocialComment.post_id == post_id,
        SocialComment.is_demo.is_(False),
    ]
    if after_id is not None:
        criteria.append(SocialComment.id > after_id)
    rows = db.scalars(
        select(SocialComment).where(*criteria)
        .order_by(SocialComment.id.asc())
        .limit(limit + 1)
    ).all()
    has_more = len(rows) > limit
    visible = rows[:limit]
    return {
        "enabled": True,
        "post_id": str(post_id),
        "comments": [{
            "id": str(comment.id),
            "message": comment.comment_text,
            "content_type": comment.content_type,
            "attachment": attachment_for_view(comment.attachment_metadata, get_settings(), workspace_id, comment.connection_id, comment.post_id),
            "permalink": comment.permalink,
            "author_name": comment.author_display_name,
            "created_time": comment.published_at.isoformat() if comment.published_at else None,
            "provider_comment_id": comment.provider_comment_id,
            "content_version": comment.current_version,
            "parent_comment_id": str(comment.parent_comment_id) if comment.parent_comment_id else None,
        } for comment in visible],
        "has_more": has_more,
        "next_after_id": str(visible[-1].id) if has_more and visible else None,
    }
