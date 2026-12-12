-- SS-026 real immutable report content; legacy rows remain distinct.
ALTER TABLE report_versions ADD COLUMN connection_id uuid,
 ADD COLUMN request_id uuid, ADD COLUMN request_hash text,
 ADD COLUMN report_manifest jsonb, ADD COLUMN manifest_sha256 text,
 ADD COLUMN document_size bigint, ADD COLUMN render_state text,
 ADD COLUMN retention_until timestamptz,
 ADD CONSTRAINT fk_report_real_case FOREIGN KEY(case_id,workspace_id,connection_id)
 REFERENCES evidence_cases(id,workspace_id,connection_id),
 ADD CONSTRAINT ck_real_report CHECK(connection_id IS NULL OR (
 request_id IS NOT NULL AND request_hash IS NOT NULL AND request_hash ~ '^[0-9a-f]{64}$'
 AND report_manifest IS NOT NULL AND jsonb_typeof(report_manifest)='object'
 AND octet_length(report_manifest::text)<=2097152
 AND manifest_sha256 IS NOT NULL AND manifest_sha256 ~ '^[0-9a-f]{64}$'
 AND document_sha256 IS NOT NULL AND document_storage_key IS NOT NULL
 AND document_size IS NOT NULL AND document_size BETWEEN 1 AND 8388608
 AND render_state IS NOT NULL AND render_state IN ('uploading','ready','failed')
 AND retention_until IS NOT NULL AND retention_until>created_at));
CREATE UNIQUE INDEX uq_real_report_request ON report_versions(case_id,request_id) WHERE connection_id IS NOT NULL;
CREATE INDEX ix_real_report_case ON report_versions(workspace_id,connection_id,case_id,version_number DESC) WHERE connection_id IS NOT NULL;
CREATE FUNCTION ss_real_report_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.connection_id IS NOT NULL THEN
 IF (to_jsonb(NEW)-ARRAY['status','approved_at','approved_by','render_state'])
    IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['status','approved_at','approved_by','render_state']) THEN
   RAISE EXCEPTION 'Report content immutable' USING ERRCODE='23514';
 END IF;
 IF OLD.render_state<>'uploading' AND NEW.render_state<>OLD.render_state THEN
   RAISE EXCEPTION 'Report render terminal' USING ERRCODE='23514';
 END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER guard_real_report_update BEFORE UPDATE ON report_versions
 FOR EACH ROW EXECUTE FUNCTION ss_real_report_guard();
