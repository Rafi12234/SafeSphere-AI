"""Durable one-Graph-page-at-a-time comment worker.

Run in a *separate* Render background worker:
    cd backend && python -m app.ingestion_worker

Uses Neon PostgreSQL for its durable queue (no Redis required for this phase).
Each claim has a lease; the cursor, comment upserts, and progress commit in the
same database transaction. A crash may repeat a Graph call but not duplicate
persisted comments. Nothing is queued unless COMMENT_INGESTION_ENABLED=true.
"""
from __future__ import annotations

import argparse
import logging
import random
import signal
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import httpx
from sqlalchemy import and_, or_, select, func, text
from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .comments import fetch_comment_batch
from .config import Settings, get_settings
from .db import get_engine
from .facebook_service import MetaAPIError, require_facebook_setup
from .models import CommentIngestionJob, SocialAuthor, SocialComment, SocialConnection, SocialPost
from .posts_service import decrypt_page_token

log = logging.getLogger("safesphere.ingestion")
LEASE_SECONDS = 120
MAX_RETRIES = 8
MAX_PAGES_PER_JOB = 20000   # safety guard; ~2 million items if every page returns 100
WORKER_SLEEP_SECONDS = 1.0


class ConnectionUnavailable(Exception):
    """A permanently unusable/disconnected Page; no credentials in its message."""


def _claim_job(engine) -> tuple[UUID, str] | None:
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        job = db.scalar(
            select(CommentIngestionJob)
            .where(
                or_(
                    and_(
                        CommentIngestionJob.status.in_(("pending", "retry")),
                        CommentIngestionJob.available_at <= now,
                    ),
                    and_(
                        CommentIngestionJob.status == "running",
                        CommentIngestionJob.lease_until < now,
                    ),
                )
            )
            .order_by(CommentIngestionJob.available_at, CommentIngestionJob.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            return None
        lease_owner = uuid4().hex
        job.lease_owner = lease_owner
        job.lease_until = now + timedelta(seconds=LEASE_SECONDS)
        job.status = "running"
        job.attempts += 1
        job.updated_at = now
        db.commit()
        return job.id, lease_owner


def _source_for_job(engine, job_id: UUID) -> tuple[str, str, str]:
    """Resolve an authorized, connected Page's post and encrypted token."""
    with Session(engine) as db:
        job = db.get(CommentIngestionJob, job_id)
        if job is None:
            raise ConnectionUnavailable("Ingestion job no longer exists")
        connection = db.get(SocialConnection, job.connection_id)
        post = db.get(SocialPost, job.post_id)
        if (
            connection is None or post is None or connection.is_demo
            or connection.status != "connected" or not connection.encrypted_token
            or connection.workspace_id != job.workspace_id
            or post.workspace_id != job.workspace_id
            or post.connection_id != job.connection_id or post.is_demo
        ):
            raise ConnectionUnavailable("Facebook Page disconnected or post is unavailable")
        return post.provider_post_id, connection.encrypted_token, job.next_cursor


def _parse_facebook_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return timestamp.replace(tzinfo=timezone.utc) if timestamp.tzinfo is None else timestamp
    except ValueError:
        return None


def persist_page(db: Session, job: CommentIngestionJob, comments: list[dict], now: datetime) -> int:
    """One bounded Graph page -> bulk upserts; caller commits with the cursor.

    Stable provider author IDs are reused. When Meta hides an author ID we store
    the displayed name directly on the comment, never invent/link an identity.
    """
    unique = {
        row["id"]: row for row in comments
        if isinstance(row, dict) and isinstance(row.get("id"), str) and row["id"]
    }
    if not unique:
        return 0

    authors = {
        row["author_provider_id"]: row.get("author_name")
        for row in unique.values() if row.get("author_provider_id")
    }
    author_ids: dict[str, UUID] = {}
    if authors:
        values = [{
            "workspace_id": job.workspace_id,
            "connection_id": job.connection_id,
            "provider_author_id": provider_id,
            "display_name": name,
            "identity_quality": "provider_id",
            "is_demo": False,
        } for provider_id, name in authors.items()]
        author_insert = insert(SocialAuthor).values(values)
        author_upsert = author_insert.on_conflict_do_update(
            index_elements=[SocialAuthor.connection_id, SocialAuthor.provider_author_id],
            index_where=SocialAuthor.provider_author_id.is_not(None),
            set_={"display_name": func.coalesce(author_insert.excluded.display_name, SocialAuthor.display_name)},
        ).returning(SocialAuthor.provider_author_id, SocialAuthor.id)
        author_ids = {provider_id: author_id for provider_id, author_id in db.execute(author_upsert).all()}

    values = []
    for record in unique.values():
        message = record.get("message")
        values.append({
            "workspace_id": job.workspace_id,
            "connection_id": job.connection_id,
            "post_id": job.post_id,
            "provider_comment_id": record["id"],
            "comment_text": message,
            "author_display_name": record.get("author_name"),
            "author_id": author_ids.get(record.get("author_provider_id")),
            "content_type": record.get("content_type") or ("text" if message else "unknown"),
            "attachment_metadata": record.get("attachment"),
            "permalink": record.get("permalink"),
            "published_at": _parse_facebook_time(record.get("created_time")),
            "captured_at": now,
            "source_status": "available",
            "is_demo": False,
        })
    comment_insert = insert(SocialComment).values(values)
    db.execute(
        comment_insert.on_conflict_do_update(
            index_elements=[SocialComment.connection_id, SocialComment.provider_comment_id],
            index_where=SocialComment.provider_comment_id.is_not(None),
            set_={
                "comment_text": comment_insert.excluded.comment_text,
                "author_display_name": comment_insert.excluded.author_display_name,
                "author_id": comment_insert.excluded.author_id,
                "content_type": comment_insert.excluded.content_type,
                "attachment_metadata": comment_insert.excluded.attachment_metadata,
                "permalink": comment_insert.excluded.permalink,
                "published_at": comment_insert.excluded.published_at,
                "captured_at": comment_insert.excluded.captured_at,
                "source_status": "available",
            },
        )
    )
    return len(values)


def _handle_failure(engine, job_id: UUID, owner: str, reason: str, *, retryable: bool) -> None:
    # Never put provider URLs, access tokens, or raw response payloads into jobs/logs.
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        job = db.scalar(select(CommentIngestionJob).where(
            CommentIngestionJob.id == job_id,
        ).with_for_update())
        if job is None or job.status != "running" or job.lease_owner != owner:
            return  # Another worker reclaimed the expired lease.
        job.retry_count += 1
        job.last_error = reason
        job.lease_owner = None
        job.lease_until = None
        job.updated_at = now
        if retryable and job.retry_count <= MAX_RETRIES:
            job.status = "retry"
            seconds = min(600, 2 ** min(job.retry_count, 9)) + random.uniform(0, 2)
            job.available_at = now + timedelta(seconds=seconds)
        else:
            job.status = "failed"
            job.finished_at = now
        db.commit()


def _commit_page(engine, job_id: UUID, owner: str, page: dict) -> None:
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        job = db.scalar(
            select(CommentIngestionJob)
            .where(CommentIngestionJob.id == job_id).with_for_update()
        )
        if job is None or job.status != "running" or job.lease_owner != owner:
            return  # Lease lost: never persist an old worker's results.

        connection = db.get(SocialConnection, job.connection_id)
        if connection is None or connection.status != "connected" or not connection.encrypted_token:
            job.status = "cancelled"
            job.last_error = "Facebook Page disconnected during ingestion"
            job.finished_at = now
        else:
            saved = persist_page(db, job, page["comments"], now)
            job.pages_fetched += 1
            job.comments_fetched += saved
            job.next_cursor = page["next_cursor"]
            job.retry_count = 0
            job.last_error = None
            if job.pages_fetched >= MAX_PAGES_PER_JOB and job.next_cursor:
                job.status = "failed"
                job.last_error = "Safety limit reached; ingestion incomplete"
                job.finished_at = now
            elif not job.next_cursor:
                job.status = "completed"
                job.finished_at = now
            else:
                job.status = "pending"
                # Very modest per-worker pacing. For multi-worker production,
                # add a coordinated per-Page rate limiter using Meta usage data.
                job.available_at = now + timedelta(milliseconds=500)
        job.lease_owner = None
        job.lease_until = None
        job.updated_at = now
        db.commit()


def process_one_page(engine, settings: Settings) -> bool:
    """Process at most one Graph API page; True means a job was claimed."""
    claim = _claim_job(engine)
    if claim is None:
        return False
    job_id, owner = claim
    try:
        post_id, ciphertext, cursor = _source_for_job(engine, job_id)
        token = decrypt_page_token(ciphertext, settings)
        with httpx.Client(timeout=15.0, follow_redirects=False) as client:
            result = fetch_comment_batch(client, settings, post_id, token, cursor)
    except (ConnectionUnavailable, ValueError):
        _handle_failure(engine, job_id, owner, "Facebook Page unavailable; reconnect or reselect it", retryable=False)
    except MetaAPIError as exc:
        # MetaAPIError.detail is intentionally sanitized by facebook_service.
        _handle_failure(
            engine, job_id, owner, exc.detail,
            retryable=exc.status in (429, 502, 503, 504),
        )
    except httpx.RequestError:
        _handle_failure(engine, job_id, owner, "Temporary Facebook network error", retryable=True)
    else:
        _commit_page(engine, job_id, owner, result)
    return True


def check_worker_ready(engine, settings: Settings) -> None:
    """Read-only prerequisite check. No Meta requests, job claims or writes."""
    require_facebook_setup(settings)
    try:
        with engine.connect() as connection:
            # A revision marker alone is insufficient: verify mapped columns
            # on the real relations used by the worker, without reading rows.
            revisions = connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
            if len(revisions) != 1 or revisions[0] in ("0001_baseline", "0002_comment_ingestion"):
                raise RuntimeError("Ingestion schema revision 0003 or compatible successor required")
            for model in (CommentIngestionJob, SocialConnection, SocialPost, SocialAuthor, SocialComment):
                connection.execute(select(model).limit(0))
    except Exception:
        # DB exception strings can include credentials or internal addresses.
        raise RuntimeError("Ingestion database is unreachable or schema is incompatible. Verify reviewed migrations.") from None


def run_worker(*, check_only: bool = False) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        settings = get_settings()
        if not check_only and not settings.comment_ingestion_enabled:
            raise SystemExit("COMMENT_INGESTION_ENABLED must be true to run the ingestion worker")
        engine = get_engine()
        check_worker_ready(engine, settings)
    except HTTPException:
        raise SystemExit("Facebook backend configuration is missing or invalid") from None
    except Exception:
        raise SystemExit("Worker preflight failed: verify database, schema and backend configuration.") from None
    log.info("Worker preflight passed (database/schema/config); ingestion enabled=%s", settings.comment_ingestion_enabled)
    if check_only:
        return
    stopped = False

    def stop(_signum, _frame):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    log.info("SafeSphere comment ingestion worker started")
    while not stopped:
        try:
            worked = process_one_page(engine, settings)
        except Exception:
            # Keep process alive after transient DB failures. Exception bodies
            # must not be logged, as DB/HTTP errors may contain credentials.
            log.error("Ingestion worker iteration failed; will retry")
            worked = False
        if not worked:
            time.sleep(WORKER_SLEEP_SECONDS)
    log.info("SafeSphere comment ingestion worker stopped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SafeSphere durable comment ingestion worker")
    parser.add_argument("--check", action="store_true", help="Read-only prerequisite check; never claims jobs or calls Meta")
    run_worker(check_only=parser.parse_args().check)
