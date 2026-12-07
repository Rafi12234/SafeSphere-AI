# Facebook comment media (controlled testing)

The live and saved comment viewers now share a normalized attachment response.
Photo and animated_image_share metadata were observed in authorized Page tests.
Video metadata is handled when present, but live video comments are unverified.

Before running the updated backend/worker against an existing database:
```sh
cd backend
python -m alembic current
# Confirm the existing baseline/migration history; back up the database.
python -m alembic upgrade head
python -m alembic current
# Expected: 0003_comment_attachments (head)
```
Never reimport the original SQL on an existing DB or autogenerate migrations.
Stop old ingestion workers during migration and restart updated services together.
The ingestion feature flag remains unchanged. Re-fetch live comments after
reloading the page; requeue saved comments to populate attachment metadata.

Photo previews use Meta's returned CDN URL, not guaranteed original-resolution
bytes. GIF sources are decoded from allowlisted GIPHY/Tenor links, with a
preview-only fallback when no source is available. Video previews are not
treated as playable videos unless Meta returns a CDN media.source URL.
The browser may encounter expired or blocked links. Refresh from Meta as needed.

The migration adds one nullable JSONB metadata column to social_comments.
This is not binary evidence storage. The existing comment_media table remains
reserved for later validated media capture, hashing, and retention. No media
downloads are performed by the backend in this change; no AI is invoked.
The public author ID exposure policy remains unchanged. No tester information,
credentials or real signed URLs are included in fixtures.
