"""Read persisted counters in bounded post scope; no Graph or full-history count."""
from sqlalchemy import text

OUTCOMES=("pending","analyzed","reused","partial","failed","unavailable","stale")


def selected_progress(db,workspace_id,connection_id,post_ids):
    rows=db.execute(text("""SELECT p.id AS post_id,p.comment_count,p.last_synced_at,
        coalesce(pc.saved,0) AS saved,coalesce(pc.available,0) AS available,
        coalesce(pc.versioned,0) AS versioned,pc.updated_at AS saved_updated_at,
        r.job_id,r.status AS run_status,r.monitor_enabled,r.budget_approved,r.fresh_partial,
        j.status AS historical_status,j.coverage,j.pages_fetched,
        a.pending,a.analyzed,a.reused,a.partial,a.failed,a.unavailable,a.stale,
        a.history_closed,a.fresh_closed,a.updated_at AS analysis_updated_at
        FROM social_posts p LEFT JOIN post_comment_counters pc ON pc.post_id=p.id
        LEFT JOIN LATERAL (SELECT * FROM analysis_runs r WHERE r.workspace_id=p.workspace_id
          AND r.post_id=p.id AND r.connection_id=p.connection_id AND r.profile='real'
          ORDER BY (r.status IN ('active','paused')) DESC,r.created_at DESC,r.job_id DESC LIMIT 1) r ON true
        LEFT JOIN analysis_run_counters a ON a.job_id=r.job_id
        LEFT JOIN comment_ingestion_jobs j ON j.id=r.job_id
        WHERE p.workspace_id=:w AND p.connection_id=:c AND p.id=ANY(:ids) AND NOT p.is_demo"""),
        {"w":workspace_id,"c":connection_id,"ids":post_ids}).mappings().all()
    run_ids=[r["job_id"] for r in rows if r["job_id"] is not None]
    batches={}
    if run_ids:
        for b in db.execute(text("""SELECT b.job_id,b.lane,b.page_number,b.member_count,
          count(m.comment_id) FILTER(WHERE m.outcome<>'pending') AS terminal
          FROM analysis_batches b LEFT JOIN analysis_batch_members m ON m.batch_id=b.id
          WHERE b.job_id=ANY(:ids) AND b.status='open'
          GROUP BY b.id,b.job_id,b.lane,b.page_number,b.member_count"""),{"ids":run_ids}).mappings():
            batches.setdefault(b["job_id"],[]).append({k:b[k] for k in ("lane","page_number","member_count","terminal")})
    result={}
    for row in rows:
        analysis=None
        if row["job_id"] is not None:
            outcomes={k:row[k] for k in OUTCOMES}
            analysis={"run_id":str(row["job_id"]),"status":row["run_status"],"historical_status":row["historical_status"],
                "coverage":row["coverage"],"monitor_enabled":row["monitor_enabled"],"budget_approved":row["budget_approved"],
                "fresh_partial":row["fresh_partial"],"outcomes":outcomes,"owned_unique":sum(outcomes.values()),
                "current_success":outcomes["analyzed"]+outcomes["reused"],"pages_fetched":row["pages_fetched"],
                "history_closed":row["history_closed"],"fresh_closed":row["fresh_closed"],
                "open_batches":batches.get(row["job_id"],[]),
                "updated_at":row["analysis_updated_at"].isoformat()}
        result[row["post_id"]]={"saved_unique":row["saved"],"available_unique":row["available"],
            "versioned_unique":row["versioned"],"provider_reported_total":row["comment_count"],
            "provider_reported_at":row["last_synced_at"].isoformat() if row["last_synced_at"] else None,
            "saved_updated_at":row["saved_updated_at"].isoformat() if row["saved_updated_at"] else None,
            "analysis":analysis}
    return result
