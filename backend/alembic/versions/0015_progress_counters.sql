-- SS-048: transactional counters; no per-poll comment or historical batch scan.
LOCK TABLE social_comments,analysis_runs,analysis_run_current,analysis_batches IN SHARE ROW EXCLUSIVE MODE;
-- statement
CREATE TABLE post_comment_counters (
 post_id uuid PRIMARY KEY,
 workspace_id uuid NOT NULL,
 connection_id uuid NOT NULL,
 saved bigint NOT NULL DEFAULT 0 CHECK(saved>=0),
 available bigint NOT NULL DEFAULT 0 CHECK(available>=0 AND available<=saved),
 versioned bigint NOT NULL DEFAULT 0 CHECK(versioned>=0 AND versioned<=saved),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(post_id,workspace_id,connection_id) REFERENCES social_posts(id,workspace_id,connection_id) ON DELETE CASCADE
);
-- statement
INSERT INTO post_comment_counters(post_id,workspace_id,connection_id,saved,available,versioned)
SELECT post_id,workspace_id,connection_id,count(*),count(*) FILTER(WHERE source_status='available'),
 count(*) FILTER(WHERE current_version>0) FROM social_comments WHERE NOT is_demo
GROUP BY post_id,workspace_id,connection_id;
-- statement
CREATE TABLE analysis_run_counters (
 job_id uuid PRIMARY KEY REFERENCES analysis_runs(job_id) ON DELETE CASCADE,
 pending bigint NOT NULL DEFAULT 0 CHECK(pending>=0),
 analyzed bigint NOT NULL DEFAULT 0 CHECK(analyzed>=0),
 reused bigint NOT NULL DEFAULT 0 CHECK(reused>=0),
 partial bigint NOT NULL DEFAULT 0 CHECK(partial>=0),
 failed bigint NOT NULL DEFAULT 0 CHECK(failed>=0),
 unavailable bigint NOT NULL DEFAULT 0 CHECK(unavailable>=0),
 stale bigint NOT NULL DEFAULT 0 CHECK(stale>=0),
 history_closed bigint NOT NULL DEFAULT 0 CHECK(history_closed>=0),
 fresh_closed bigint NOT NULL DEFAULT 0 CHECK(fresh_closed>=0),
 updated_at timestamptz NOT NULL DEFAULT now()
);
-- statement
ALTER TABLE analysis_run_current ADD COLUMN count_bucket text NOT NULL DEFAULT 'pending'
 CHECK(count_bucket IN ('pending','analyzed','reused','partial','failed','unavailable','stale'));
-- statement
UPDATE analysis_run_current r SET count_bucket=CASE WHEN c.current_version=r.content_version
 AND c.source_status='available' AND NOT c.is_demo THEN r.outcome ELSE 'stale' END
FROM social_comments c WHERE c.id=r.comment_id;
-- statement
INSERT INTO analysis_run_counters(job_id,pending,analyzed,reused,partial,failed,unavailable,stale,history_closed,fresh_closed)
SELECT a.job_id,coalesce(r.pending,0),coalesce(r.analyzed,0),coalesce(r.reused,0),coalesce(r.partial,0),
 coalesce(r.failed,0),coalesce(r.unavailable,0),coalesce(r.stale,0),coalesce(b.history_closed,0),coalesce(b.fresh_closed,0)
FROM analysis_runs a
LEFT JOIN (SELECT job_id,count(*) FILTER(WHERE count_bucket='pending') pending,
 count(*) FILTER(WHERE count_bucket='analyzed') analyzed,count(*) FILTER(WHERE count_bucket='reused') reused,
 count(*) FILTER(WHERE count_bucket='partial') partial,count(*) FILTER(WHERE count_bucket='failed') failed,
 count(*) FILTER(WHERE count_bucket='unavailable') unavailable,count(*) FILTER(WHERE count_bucket='stale') stale
 FROM analysis_run_current GROUP BY job_id) r ON r.job_id=a.job_id
LEFT JOIN (SELECT job_id,count(*) FILTER(WHERE status='closed' AND lane='history') history_closed,
 count(*) FILTER(WHERE status='closed' AND lane='fresh') fresh_closed FROM analysis_batches GROUP BY job_id) b ON b.job_id=a.job_id;
-- statement
CREATE INDEX ix_analysis_current_comment ON analysis_run_current(comment_id);
-- statement
CREATE INDEX ix_analysis_real_latest ON analysis_runs(workspace_id,post_id,((status IN ('active','paused'))) DESC,created_at DESC,job_id DESC) WHERE profile='real';
-- statement
CREATE FUNCTION ss_init_run_counter() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 INSERT INTO analysis_run_counters(job_id) VALUES(NEW.job_id);
 RETURN NEW;
END $$;
-- statement
CREATE TRIGGER ss_init_run_counter AFTER INSERT ON analysis_runs FOR EACH ROW EXECUTE FUNCTION ss_init_run_counter();
-- statement
CREATE FUNCTION ss_current_bucket() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 SELECT CASE WHEN c.current_version=NEW.content_version AND c.source_status='available' AND NOT c.is_demo
 THEN NEW.outcome ELSE 'stale' END INTO NEW.count_bucket FROM social_comments c WHERE c.id=NEW.comment_id;
 NEW.count_bucket:=coalesce(NEW.count_bucket,'stale');
 RETURN NEW;
END $$;
-- statement
CREATE TRIGGER ss_current_bucket BEFORE INSERT OR UPDATE OF content_version,outcome,count_bucket ON analysis_run_current FOR EACH ROW EXECUTE FUNCTION ss_current_bucket();
-- statement
CREATE FUNCTION ss_run_counter_delta(j uuid,b text,d bigint) RETURNS void LANGUAGE sql AS $$
 UPDATE analysis_run_counters SET
 pending=pending+CASE WHEN b='pending' THEN d ELSE 0 END,
 analyzed=analyzed+CASE WHEN b='analyzed' THEN d ELSE 0 END,
 reused=reused+CASE WHEN b='reused' THEN d ELSE 0 END,
 partial=partial+CASE WHEN b='partial' THEN d ELSE 0 END,
 failed=failed+CASE WHEN b='failed' THEN d ELSE 0 END,
 unavailable=unavailable+CASE WHEN b='unavailable' THEN d ELSE 0 END,
 stale=stale+CASE WHEN b='stale' THEN d ELSE 0 END,updated_at=now()
 WHERE job_id=j;
$$;
-- statement
CREATE FUNCTION ss_run_counter_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' AND OLD.count_bucket=NEW.count_bucket AND OLD.job_id=NEW.job_id THEN RETURN NEW; END IF;
 IF TG_OP<>'INSERT' THEN PERFORM ss_run_counter_delta(OLD.job_id,OLD.count_bucket,-1); END IF;
 IF TG_OP<>'DELETE' THEN PERFORM ss_run_counter_delta(NEW.job_id,NEW.count_bucket,1); RETURN NEW; END IF;
 RETURN OLD;
END $$;
-- statement
CREATE TRIGGER ss_run_counter_change AFTER INSERT OR UPDATE OR DELETE ON analysis_run_current FOR EACH ROW EXECUTE FUNCTION ss_run_counter_change();
-- statement
CREATE FUNCTION ss_batch_counter_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' AND OLD.status=NEW.status AND OLD.lane=NEW.lane AND OLD.job_id=NEW.job_id THEN RETURN NEW; END IF;
 IF TG_OP<>'INSERT' AND OLD.status='closed' THEN
 UPDATE analysis_run_counters SET history_closed=history_closed-CASE WHEN OLD.lane='history' THEN 1 ELSE 0 END,
 fresh_closed=fresh_closed-CASE WHEN OLD.lane='fresh' THEN 1 ELSE 0 END,updated_at=now() WHERE job_id=OLD.job_id;
 END IF;
 IF TG_OP<>'DELETE' THEN
 IF NEW.status='closed' THEN
 UPDATE analysis_run_counters SET history_closed=history_closed+CASE WHEN NEW.lane='history' THEN 1 ELSE 0 END,
 fresh_closed=fresh_closed+CASE WHEN NEW.lane='fresh' THEN 1 ELSE 0 END,updated_at=now() WHERE job_id=NEW.job_id;
 END IF;
 RETURN NEW;
 END IF;
 RETURN OLD;
END $$;
-- statement
CREATE TRIGGER ss_batch_counter_change AFTER INSERT OR UPDATE OR DELETE ON analysis_batches FOR EACH ROW EXECUTE FUNCTION ss_batch_counter_change();
-- statement
CREATE FUNCTION ss_comment_counter_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' AND OLD.post_id=NEW.post_id AND OLD.workspace_id=NEW.workspace_id AND OLD.connection_id=NEW.connection_id
 AND OLD.is_demo=NEW.is_demo AND OLD.source_status=NEW.source_status AND OLD.current_version=NEW.current_version THEN RETURN NEW; END IF;
 IF TG_OP<>'INSERT' AND NOT OLD.is_demo THEN
 UPDATE post_comment_counters SET saved=saved-1,available=available-(OLD.source_status='available')::int,
 versioned=versioned-(OLD.current_version>0)::int,updated_at=now() WHERE post_id=OLD.post_id;
 END IF;
 IF TG_OP<>'DELETE' THEN
 IF NOT NEW.is_demo THEN
 INSERT INTO post_comment_counters(post_id,workspace_id,connection_id,saved,available,versioned)
 VALUES(NEW.post_id,NEW.workspace_id,NEW.connection_id,1,(NEW.source_status='available')::int,(NEW.current_version>0)::int)
 ON CONFLICT(post_id) DO UPDATE SET saved=post_comment_counters.saved+1,available=post_comment_counters.available+excluded.available,
 versioned=post_comment_counters.versioned+excluded.versioned,updated_at=now();
 END IF;
 IF TG_OP='UPDATE' AND (OLD.current_version<>NEW.current_version OR OLD.source_status<>NEW.source_status OR OLD.is_demo<>NEW.is_demo) THEN
 UPDATE analysis_run_current SET count_bucket=CASE WHEN content_version=NEW.current_version AND NEW.source_status='available'
 AND NOT NEW.is_demo THEN outcome ELSE 'stale' END WHERE comment_id=NEW.id
 AND count_bucket IS DISTINCT FROM CASE WHEN content_version=NEW.current_version AND NEW.source_status='available'
 AND NOT NEW.is_demo THEN outcome ELSE 'stale' END;
 END IF;
 RETURN NEW;
 END IF;
 RETURN OLD;
END $$;
-- statement
CREATE TRIGGER ss_comment_counter_change AFTER INSERT OR UPDATE OF post_id,workspace_id,connection_id,is_demo,source_status,current_version OR DELETE
 ON social_comments FOR EACH ROW EXECUTE FUNCTION ss_comment_counter_change();
