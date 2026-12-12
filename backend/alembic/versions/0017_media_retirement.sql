-- SS-044: immutable object generations and durable retirement tombstones.
-- Existing keys and asset/occurrence references are preserved.
ALTER TABLE media_assets DROP CONSTRAINT media_assets_status_check;
ALTER TABLE media_assets DROP CONSTRAINT media_assets_workspace_id_connection_id_sha256_hex_key;
ALTER TABLE media_assets
 ADD CONSTRAINT ck_media_asset_status CHECK(status IN ('reserved','ready','retiring','retired')),
 ADD COLUMN cleanup_due_at timestamptz,
 ADD COLUMN cleanup_lease_owner text,
 ADD COLUMN cleanup_lease_until timestamptz,
 ADD COLUMN cleanup_attempts integer NOT NULL DEFAULT 0 CHECK(cleanup_attempts>=0),
 ADD COLUMN cleanup_verified_at timestamptz,
 ADD COLUMN cleanup_error text,
 ADD CONSTRAINT ck_media_cleanup_lease CHECK((cleanup_lease_owner IS NULL)=(cleanup_lease_until IS NULL));
CREATE UNIQUE INDEX uq_media_assets_active_hash
 ON media_assets(workspace_id,connection_id,sha256_hex) WHERE status IN ('reserved','ready');
CREATE INDEX ix_media_assets_retention_scope ON media_assets(workspace_id,connection_id,id);
ALTER TABLE comment_media DROP CONSTRAINT comment_media_capture_status_check;
ALTER TABLE comment_media ADD CONSTRAINT ck_media_capture_status
 CHECK(capture_status IN ('legacy','pending','running','retry','ready','unavailable','failed','cancelled','expired'));
