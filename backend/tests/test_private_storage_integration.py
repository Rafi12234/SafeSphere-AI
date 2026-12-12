"""Real S3 protocol smoke for SS-044/045; only a disposable localhost CI stack."""
import base64
from contextlib import contextmanager
import hashlib
from io import BytesIO
import os
import socket
import threading
import time
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import ingestion, ingestion_worker, stored_media
from app.config import get_settings
from app.db import get_engine
from app.media_storage import PrivateStorage, StorageError
from app.media_worker import process_one_media
from app.models import SocialConnection
from test_ingestion_integration import account, fixture_page, ORIGIN

pytestmark = pytest.mark.skipif(
    os.getenv("SAFESPHERE_RUN_S3_TESTS") != "1",
    reason="Requires isolated PostgreSQL and local S3-compatible storage",
)

@contextmanager
def live_test_server():
    # Bind an ephemeral loopback port before starting Uvicorn; no public listener.
    import uvicorn
    from app.main import app
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", lifespan="off"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        port = listener.getsockname()[1]
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert server.started, "Disposable HTTP server did not start"
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive(), "Disposable HTTP server did not stop"


def browser_playback(client, outsider, rows):
    from playwright.sync_api import sync_playwright
    with live_test_server() as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            def session(http_client):
                context = browser.new_context()
                context.add_cookies([{"name": cookie.name, "value": cookie.value, "url": origin}
                                     for cookie in http_client.cookies.jar])
                return context
            with session(client) as context:
                page = context.new_page()
                page.goto(origin + "/openapi.json")
                media = {r["media_type"]: f"/media/{r['id']}/content" for r in rows}
                # Real Chromium decoders fetch actual authenticated HTTP/S3 bytes.
                # This is browser transport/decoding smoke, not the Next.js UI.
                page.set_content(f'<img id="image" src="{media["image"]}">'
                                 f'<img id="gif" src="{media["gif"]}">'
                                 f'<video id="video" src="{media["video"]}" muted preload="auto"></video>')
                page.wait_for_function("['image','gif'].every(id => {const el=document.getElementById(id);return el.complete && el.naturalWidth>0})")
                page.wait_for_function("document.getElementById('video').readyState >= 2")
                page.locator("#video").evaluate("(video) => video.play()")
                page.wait_for_function("document.getElementById('video').currentTime > 0.1")
                assert page.locator("#video").evaluate("(video) => video.videoWidth") == 16
            with session(outsider) as context:
                for path in media.values():
                    response = context.request.get(origin + path)
                    assert response.status == 404
        finally:
            browser.close()


def test_capture_and_playback_real_s3_protocol(monkeypatch):
    url = urlsplit(os.environ.get("DATABASE_URL", ""))
    assert (url.hostname, url.username, url.path) == (
        "localhost", "safesphere_media_ci", "/safesphere_media_ci"
    ), "Refusing storage integration on a non-disposable database"
    settings = get_settings().model_copy(update={
        "comment_ingestion_enabled": True,
        "media_storage_enabled": True,
        "media_s3_endpoint": "http://127.0.0.1:9000",
        "media_s3_allow_local_http": True,
        "media_s3_bucket": "safesphere-media-ci",
        "media_s3_access_key": "media-ci-access",
        "media_s3_secret_key": "media-ci-secret-only",
        "facebook_token_encryption_key": Fernet.generate_key().decode(),
    })
    monkeypatch.setattr(ingestion, "get_settings", lambda: settings)
    monkeypatch.setattr(stored_media, "get_settings", lambda: settings)
    engine = get_engine()
    with engine.connect() as db:
        assert db.execute(text("SELECT current_database()")).scalar_one() == "safesphere_media_ci"
        assert db.execute(text("SELECT count(*) FROM media_assets")).scalar_one() == 0

    store = PrivateStorage(settings)
    store.client.create_bucket(Bucket=store.bucket)
    client, workspace = account()
    outsider, _ = account()
    try:
        connection, post = fixture_page(workspace, settings)
        with Session(engine) as db:
            db.get(SocialConnection, connection).retention_days = 7
            db.commit()

        # Locally generated tiny PNG, two-frame GIF and 16x16 VP8 WebM.
        # No personal/provider data, and no third-party media downloads.
        payloads = {
            "image": (base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jS1cAAAAASUVORK5CYII="), "image/png"),
            "gif": (base64.b64decode("R0lGODlhAgACAIEAAP8AAAAAAAAAAAAAACH/C05FVFNDQVBFMi4wAwEAAAAh+QQAFAAAACwAAAAAAgACAAAIBgABCAQQEAAh+QQBFAABACwAAAAAAgACAIEAAP8AAAAAAAAAAAAIBgABCAQQEAA7"), "image/gif"),
            "video": (base64.b64decode("GkXfo59ChoEBQveBAULygQRC84EIQoKEd2VibUKHgQJChYECGFOAZwEAAAAAAAJGEU2bdLpNu4tTq4QVSalmU6yBoU27i1OrhBZUrmtTrIHWTbuMU6uEElTDZ1OsggEjTbuMU6uEHFO7a1OsggIw7AEAAAAAAABZAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVSalmsCrXsYMPQkBNgIxMYXZmNjEuNy4xMDNXQYxMYXZmNjEuNy4xMDNEiYhAj0AAAAAAABZUrmvIrgEAAAAAAAA/14EBc8WIxFiGaCHVZr6cgQAitZyDdW5kiIEAhoVWX1ZQOIOBASPjg4QO5rKA4JCwgRC6gRCagQJVsIRVuYEBElTDZ/tzc59jwIBnyJlFo4dFTkNPREVSRIeMTGF2ZjYxLjcuMTAzc3PWY8CLY8WIxFiGaCHVZr5nyKFFo4dFTkNPREVSRIeUTGF2YzYxLjE5LjEwMSBsaWJ2cHhnyKFFo4hEVVJBVElPTkSHkzAwOjAwOjAxLjAwMDAwMDAwMAAfQ7Z1QIfngQCjvYEAAIDwAgCdASoQABAAAEcIhYWIhYSIAgICdaoD+AP6Ag1NGAD+/W7z/+OZNzDE/45t//FhPA4oyP/xUQCjlYEA+gCxAQABEBAAGAAYWC/0AAgAAKOVgQH0ALEBAAEQEAAYABhYL/QACAAAo5WBAu4AsQEAARAQABgAGFgv9AAIAAAcU7trkbuPs4EAt4r3gQHxggGj8IED"), "video/webm"),
        }
        records = [
            {"id": ident, "attachment": {"media_type": kind,
                "source_url": "https://scontent.fbcdn.net/" + ident}}
            for ident, kind in (("image-one", "image"), ("image-two", "image"),
                                ("gif-one", "gif"), ("video-one", "video"))
        ]
        records.append({"id": "text-one", "message": "Synthetic only"})
        monkeypatch.setattr(ingestion_worker, "fetch_comment_batch",
                            lambda *a, **k: {"comments": records, "next_cursor": None})

        @contextmanager
        def download(source, kind):
            payload, mime = payloads[kind]
            with BytesIO(payload) as stream:
                yield stream, hashlib.sha256(payload).hexdigest(), len(payload), mime

        assert client.post("/ingestion/jobs", json={"post_ids": [str(post)]},
                           headers={"Origin": ORIGIN}).status_code == 202
        assert ingestion_worker.process_one_page(engine, settings)
        for _ in range(4):
            assert process_one_media(engine, settings, downloader=download)
        assert not process_one_media(engine, settings, downloader=download)

        with Session(engine) as db:
            rows = db.execute(text("""SELECT m.id,m.media_type,a.storage_key
                FROM comment_media m JOIN media_assets a ON a.id=m.asset_id
                WHERE m.post_id=:p AND m.capture_status='ready' AND a.status='ready'"""),
                {"p": post}).mappings().all()
            assert len(rows) == 4
            assert len({r["storage_key"] for r in rows}) == 3

        keys = store.client.list_objects_v2(Bucket=store.bucket)["Contents"]
        assert len(keys) == 3
        saved = client.get(f"/ingestion/posts/{post}/comments").json()["comments"]
        assert sum(bool(r["attachment"] and r["attachment"].get("stored_media"))
                   for r in saved) == 4

        for row in rows:
            payload, mime = payloads[row["media_type"]]
            path = f"/media/{row['id']}/content"
            full = client.get(path)
            assert full.status_code == 200 and full.content == payload
            assert full.headers["content-type"] == mime
            assert {directive.strip().lower() for directive in full.headers["cache-control"].split(",")} == {"private", "no-store"}
            part = client.get(path, headers={"Range": "bytes=1-3"})
            assert part.status_code == 206 and part.content == payload[1:4]
            assert part.headers["content-range"] == f"bytes 1-3/{len(payload)}"
            assert client.get(path, headers={"Range": "bytes=9999-"}).status_code == 416
            assert outsider.get(path).status_code == 404
            anonymous = httpx.get(f"{settings.media_s3_endpoint}/{store.bucket}/{row['storage_key']}", timeout=5)
            assert anonymous.status_code == 403
            with pytest.raises(StorageError):
                store.open_verified(row["storage_key"], "0" * 64, len(payload), mime)

        if os.getenv("SAFESPHERE_RUN_BROWSER_TESTS") == "1":
            browser_playback(client, outsider, rows)

        # A retained object is inaccessible once the DB retention deadline passes.
        with Session(engine) as db:
            db.execute(text("UPDATE comment_media SET retention_until=now()-interval '1 day' WHERE post_id=:p"), {"p": post})
            db.commit()
        for row in rows:
            assert client.get(f"/media/{row['id']}/content").status_code == 404
        saved = client.get(f"/ingestion/posts/{post}/comments").json()["comments"]
        assert all(r["attachment"]["source_url"] is None
                   for r in saved if r["attachment"])
        assert client.delete("/facebook/connection", params={"connection_id": str(connection)},
                             headers={"Origin": ORIGIN}).status_code == 200
        for row in rows:
            assert client.get(f"/media/{row['id']}/content").status_code == 404
    finally:
        client.close()
        outsider.close()
