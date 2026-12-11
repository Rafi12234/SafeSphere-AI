"""D13 historical batch boundary; no model adapter or public analysis launch.

Every transition uses the existing job lock first. Production worker claims
preparation jobs only until the real orchestration/cost/authorization gate ships.
Tests may explicitly exercise analysis claims with synthetic provider data.
Future stage writers must acquire the same job lock, validate the lease and
persist real results before terminal stage/member states. Never expose a generic
terminal-state mutation endpoint or use this scaffold as simulated real AI.
"""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session
from .comment_versions import sync_state
from .processing_queue import enqueue_stages
from .models import CommentIngestionJob, SocialConnection, Workspace

ACTIVE_JOB_STATUSES = ("pending","running","retry","awaiting_analysis")
TERMINAL_STAGE = ("succeeded","reused","partial","failed","unavailable")
GOOD_STAGE = ("succeeded","reused")


def required_stages(snapshot):
    if snapshot.get("source_status") != "available":
        return ()
    stages = []
    message = snapshot.get("text")
    if isinstance(message,str) and message.strip():
        stages.append("text")
    attachment = snapshot.get("attachment")
    if isinstance(attachment,dict):
        kind = attachment.get("media_type")
        if kind in ("image","gif","video"):
            stages.append(kind)
        else:
            # Unknown attachment is an explicit coverage gap, not text-only success.
            stages.append("unknown_media")
    if len(stages)>1 and "fusion" not in stages:
        stages.append("fusion")
    return tuple(stages)


def open_batch(db, job, members, now):
    """Called in the same transaction as source versions and page checkpoint."""
    if job.execution_kind != "analysis" or job.status != "running" or len(members)>100:
        raise ValueError("Invalid analysis batch state")
    batch_id = uuid4()
    scope = {"w":job.workspace_id,"c":job.connection_id,"p":job.post_id}
    db.execute(text("""INSERT INTO analysis_batches(id,job_id,workspace_id,connection_id,post_id,page_number,member_count,created_at)
        VALUES (:b,:j,:w,:c,:p,:n,:count,:now)"""),
        {**scope,"b":batch_id,"j":job.id,"n":job.pages_fetched,"count":len(members),"now":now})
    member_rows=[]
    stage_rows=[]
    for comment_id,version,snapshot in members:
        stages=required_stages(snapshot)
        member_rows.append({**scope,"b":batch_id,"id":comment_id,"v":version,"outcome":"pending" if stages else "unavailable"})
        stage_rows.extend({"b":batch_id,"id":comment_id,"v":version,"stage":stage,
                           "status":"unavailable" if stage=="unknown_media" else "pending"} for stage in stages)
    if member_rows:
        db.execute(text("""INSERT INTO analysis_batch_members(batch_id,workspace_id,connection_id,post_id,comment_id,content_version,outcome)
            VALUES (:b,:w,:c,:p,:id,:v,:outcome)"""),member_rows)
    if stage_rows:
        db.execute(text("""INSERT INTO analysis_batch_stages(batch_id,comment_id,content_version,stage,status)
            VALUES (:b,:id,:v,:stage,:status)"""),stage_rows)
    enqueue_stages(db,batch_id)
    job.status="awaiting_analysis"


def advance_preparation(job, now, max_pages):
    """Existing retrieval-only behavior; never used to release an analysis batch."""
    if job.execution_kind != "preparation":
        raise ValueError("Analysis requires terminal batch barrier")
    if not job.next_cursor:
        job.status="completed"
        job.coverage="exhausted"
        job.finished_at=now
    elif job.sync_mode=="window" and job.pages_fetched>=job.page_budget:
        job.status="completed"
        job.coverage="bounded"
        job.next_cursor=None
        job.finished_at=now
    elif job.pages_fetched>=max_pages:
        job.status="failed"
        job.coverage="incomplete"
        job.last_error="Safety limit reached; ingestion incomplete"
        job.finished_at=now
    else:
        job.status="pending"
        job.available_at=now+timedelta(milliseconds=500)


def _try_close(db, job, now, max_pages):
    if job.execution_kind!="analysis" or job.status!="awaiting_analysis":
        return False
    batch=db.execute(text("""SELECT id,member_count FROM analysis_batches
        WHERE job_id=:j AND status='open' FOR UPDATE"""),{"j":job.id}).mappings().one_or_none()
    if batch is None:
        raise ValueError("Missing open batch")
    ident=batch["id"]
    members=db.execute(text("""SELECT comment_id,content_version,outcome FROM analysis_batch_members
        WHERE batch_id=:b"""),{"b":ident}).mappings().all()
    stages=db.execute(text("""SELECT comment_id,content_version,status FROM analysis_batch_stages
        WHERE batch_id=:b"""),{"b":ident}).mappings().all()
    if len(members)!=batch["member_count"]:
        raise ValueError("Batch membership missing")
    grouped={}
    for stage in stages:
        grouped.setdefault((stage["comment_id"],stage["content_version"]),[]).append(stage["status"])
    partial=False
    for member in members:
        outcome=member["outcome"]
        statuses=grouped.get((member["comment_id"],member["content_version"]),[])
        if outcome=="pending" or any(s not in TERMINAL_STAGE for s in statuses):
            return False
        if outcome in ("analyzed","reused") and (not statuses or any(s not in GOOD_STAGE for s in statuses)):
            return False
        if outcome not in ("analyzed","reused"):
            partial=True
    job.analysis_partial=job.analysis_partial or partial
    db.execute(text("UPDATE analysis_batches SET status='closed',closed_at=:now WHERE id=:b"),
               {"b":ident,"now":now})
    if not job.next_cursor:
        job.status="failed" if job.analysis_partial else "completed"
        job.coverage="incomplete" if job.analysis_partial else "exhausted"
        job.last_error="Analysis has partial or failed outcomes" if job.analysis_partial else None
        job.finished_at=now
    elif job.pages_fetched>=max_pages:
        job.status="failed"
        job.coverage="incomplete"
        job.last_error="Historical page safety limit reached"
        job.finished_at=now
    else:
        job.status="pending"
        job.available_at=now+timedelta(milliseconds=500)
    job.updated_at=now
    return True


def release_ready_batch(engine, job_id, *, max_pages=20000):
    """Internal boundary only. Terminal outcomes must be written by future trusted stage workers.

    Serializes with fetch/cancellation and fails closed on revoked authorization.
    No production caller until SS-050 stage execution and budget/pause gates ship.
    """
    now=datetime.now(timezone.utc)
    with Session(engine) as db:
        job=db.scalar(select(CommentIngestionJob).where(CommentIngestionJob.id==job_id).with_for_update())
        if job is None or job.execution_kind!="analysis" or job.status!="awaiting_analysis":
            return False
        connection=db.scalar(select(SocialConnection).where(SocialConnection.id==job.connection_id).with_for_update())
        workspace=db.get(Workspace,job.workspace_id)
        if (workspace is None or workspace.status!="active" or connection is None or connection.workspace_id!=job.workspace_id or connection.is_demo
                or connection.status!="connected" or not connection.encrypted_token
                or not (connection.capabilities or {}).get("selected")
                or "pages_read_user_content" not in (connection.granted_scopes or [])):
            return False
        if not _try_close(db,job,now,max_pages):
            return False
        sync_state(db,job,now)
        db.commit()
        return True
