"""Durable bounded synthetic trial worker. External IO outside transactions.

A crashed/uncertain dispatch is never replayed automatically. All persisted
objects have reserved descriptors before upload. No real comments are read.
"""
import json,time,logging
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from io import BytesIO
from sqlalchemy import text
from sqlalchemy.orm import Session
from . import trial_samples as samples,trial_report as reports,gemini_demo_transport as g
from .media_storage import PrivateStorage,storage_key

def j(value):return json.dumps(value,ensure_ascii=False,allow_nan=False)
def prefix(row):return f"workspaces/{row['workspace_id']}/trials/{row['id']}"
def asset_key(settings,row,item):
    return storage_key(settings,f"{prefix(row)}/media/{item['sha']}/{item['id']}")
def pdf_key(settings,row,sha):
    return storage_key(settings,f"{prefix(row)}/reports/{row['id']}/{sha}.pdf")

def read_pdf(settings,row,store_factory=PrivateStorage):
    if not row["reports"]:raise ValueError("Report missing")
    meta=row["reports"][-1]
    if meta["revision"]!=row["revision"] or meta["key"]!=pdf_key(settings,row,meta["sha"]):raise ValueError("Report descriptor mismatch")
    with store_factory(settings).open_verified(meta["key"],meta["sha"],meta["size"],"application/pdf") as stream:
        raw=stream.read(meta["size"]+1)
    if len(raw)!=meta["size"] or sha256(raw).hexdigest()!=meta["sha"] or not raw.startswith(b"%PDF-"):raise ValueError("PDF mismatch")
    return raw

def claim(engine):
    with Session(engine) as db:
        # Incomplete external calls remain blocked; no automatic replay.
        db.execute(text("""UPDATE hackathon_trials SET state='blocked',error='Interrupted trial; review before abandoning',updated_at=now()
            WHERE state='working' AND claimed_at<now()-interval '15 minutes'"""))
        db.execute(text("""UPDATE hackathon_trials SET state='send_uncertain',error='Email acceptance unknown; inspect inbox',updated_at=now()
            WHERE state='sending' AND claimed_at<now()-interval '5 minutes'"""))
        row=db.execute(text("""SELECT t.* FROM hackathon_trials t JOIN workspace_memberships m
            ON m.workspace_id=t.workspace_id AND m.user_id=t.actor_id
            JOIN workspaces w ON w.id=t.workspace_id JOIN users u ON u.id=t.actor_id
            WHERE t.state='queued' AND t.available_at<=now() AND m.role IN ('owner','admin')
            AND m.status='active' AND w.status='active' AND u.is_active
            ORDER BY t.available_at,t.id LIMIT 1 FOR UPDATE OF t SKIP LOCKED""")).mappings().one_or_none()
        if row is None:db.commit();return None
        row=dict(row)
        db.execute(text("UPDATE hackathon_trials SET state='working',claimed_at=now(),updated_at=now(),error=NULL WHERE id=:id"),row)
        db.commit();return row

def write(engine,row,*,state="working",step=None,items=None,history=None,capture=None,error=None,delay=0):
    with Session(engine) as db:
        changed=db.execute(text("""UPDATE hackathon_trials SET state=:state,step=:step,items=CAST(:items AS jsonb),
            reports=CAST(:reports AS jsonb),capture_summary=CAST(:capture AS jsonb),error=:error,available_at=now()+make_interval(secs=>:delay),updated_at=now()
            WHERE id=:id AND workspace_id=:w AND state='working' AND step=:old AND revision=:rev"""),
            {"state":state,"step":row["step"] if step is None else step,"items":j(row["items"] if items is None else items),
            "reports":j(row["reports"] if history is None else history),"capture":j(row["capture_summary"] if capture is None else capture),"error":error,"delay":float(delay),
            "id":row["id"],"w":row["workspace_id"],"old":row["step"],"rev":row["revision"]}).rowcount
        db.commit()
        if changed!=1:raise ValueError("Trial fence changed")

def capture_snapshot(engine,row):
    # Counts only. No source text, Page/account identifiers, URLs, author data,
    # or actual media are passed into the unpaid synthetic analysis.
    with Session(engine) as db:
        job=db.execute(text("""SELECT j.id,j.workspace_id,j.connection_id,j.post_id,j.status,j.coverage,j.pages_fetched,j.comments_fetched
            FROM comment_ingestion_jobs j JOIN social_connections c ON c.id=j.connection_id AND c.workspace_id=j.workspace_id
            WHERE j.id=:id AND j.workspace_id=:w AND j.execution_kind='preparation' AND j.sync_mode='history'
            AND NOT c.is_demo AND c.status='connected' AND c.encrypted_token IS NOT NULL AND c.retention_days IS NOT NULL
            AND c.capabilities->>'selected'='true'"""),{"id":row["capture_job_id"],"w":row["workspace_id"]}).mappings().one_or_none()
        if not job:return None
        saved=db.execute(text("""SELECT count(*) FROM social_comments WHERE workspace_id=:workspace_id
            AND connection_id=:connection_id AND post_id=:post_id AND NOT is_demo AND source_status='available'"""),job).scalar_one()
        media=db.execute(text("""SELECT m.capture_status,count(*) FROM comment_media m JOIN social_comments c ON c.id=m.comment_id
            AND c.workspace_id=m.workspace_id AND c.connection_id=m.connection_id AND c.post_id=m.post_id
            AND c.current_version=m.content_version WHERE m.workspace_id=:workspace_id AND m.connection_id=:connection_id
            AND m.post_id=:post_id AND NOT m.is_demo AND NOT c.is_demo AND c.source_status='available' GROUP BY m.capture_status"""),job).all()
        return {"status":job["status"],"coverage":job["coverage"],"pages":job["pages_fetched"],
            "observations":job["comments_fetched"],"saved":saved,"media":{k:v for k,v in media}}

def process_one(engine,settings,*,store_factory=PrivateStorage,analyzer=samples.analyze):
    if settings.safesphere_profile!="hackathon":return False
    row=claim(engine)
    if row is None:return False
    try:
        step=row["step"]
        if step==-2:
            snapshot=capture_snapshot(engine,row)
            if snapshot is None:
                write(engine,row,state="blocked",error="Authorized Page or retention unavailable")
            elif snapshot["status"] in ("pending","running","retry","retrying"):
                write(engine,row,state="queued",capture=snapshot,delay=3)
            elif snapshot["status"]!="completed":
                write(engine,row,state="blocked",capture=snapshot,error="Real Page capture did not complete; inspect Posts")
            elif any(snapshot["media"].get(k,0) for k in ("pending","running","retry")):
                write(engine,row,state="queued",capture=snapshot,delay=3)
            else:
                write(engine,row,state="queued",step=-1,capture=snapshot)
        elif step==-1:
            items,originals=samples.new_items()
            for item in items:
                if "sha" in item:item["key"]=asset_key(settings,row,item)
            write(engine,row,items=items);row["items"]=items
            store=store_factory(settings)
            for item in items:
                if "sha" in item:store.put_verified(item["key"],BytesIO(originals[item["id"]]),item["sha"],item["size"],item["mime"])
            write(engine,row,state="queued",step=0)
        elif 0<=step<4:
            items=row["items"]
            if len(items)!=4 or not samples.descriptor_valid(items[step],step):raise ValueError("Trial sample mismatch")
            item=items[step];raw=None
            if "sha" in item:
                if item["key"]!=asset_key(settings,row,item):raise ValueError("Media descriptor mismatch")
                with store_factory(settings).open_verified(item["key"],item["sha"],item["size"],item["mime"]) as stream:raw=stream.read(item["size"]+1)
            result=analyzer(settings,item,step,raw)
            items[step]={**item,**result}
            write(engine,row,state="queued",step=step+1,items=items,delay=61 if step<3 else 0)
        elif step==4:
            if len(row["items"])!=4 or any(x.get("outcome") not in ("validated","no_result_review_required") for x in row["items"]):raise ValueError("Trial incomplete")
            raw=reports.render(row);sha=sha256(raw).hexdigest();key=pdf_key(settings,row,sha)
            history=row["reports"]+[{"revision":row["revision"],"sha":sha,"key":key,"size":len(raw)}]
            write(engine,row,history=history);row["reports"]=history
            store_factory(settings).put_verified(key,BytesIO(raw),sha,len(raw),"application/pdf")
            read_pdf(settings,row,store_factory)
            write(engine,row,state="review")
    except g.Quota as exc:
        # Local rolling cap can wait; provider refusal or daily cap is operator-visible.
        write(engine,row,state="blocked",error="Gemini quota reached; no automatic provider retry")
    except g.Blocked:
        write(engine,row,state="blocked",error="Gemini unavailable or earlier call needs review")
    except Exception:
        write(engine,row,state="failed",error="Trial storage, media or response validation failed; no automatic retry")
    return True

def main():
    from .config import get_settings
    from .db import get_engine
    s=get_settings()
    if s.safesphere_profile!="hackathon":raise SystemExit("Trial worker requires hackathon profile")
    while True:
        try:
            if not process_one(get_engine(),s):time.sleep(1)
        except Exception:logging.getLogger("safesphere.trial").error("Trial worker iteration failed");time.sleep(3)
if __name__=="__main__":main()
