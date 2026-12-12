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
        # Generate a fully decodable PNG for the model-input fixture.
        from PIL import Image
        png=BytesIO()
        Image.new("RGB",(24,24),"blue").save(png,format="PNG")
        payloads["image"]=(png.getvalue(),"image/png")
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

        # A2 input preparation: explicit internal real-profile fixture, no AI
        # request. It reads only authorized exact-version retained assets.
        from datetime import datetime,timezone
        from app.ai_media_input import prepare_media_source,current_source
        from app.ai_results import digest
        from app.batch_boundary import insert_batch
        from app.models import CommentIngestionJob
        from app.processing_queue import claim_task
        with Session(engine) as db:
            members=db.execute(text("""SELECT v.comment_id,v.version,v.snapshot
                FROM comment_versions v JOIN comment_media m ON m.comment_id=v.comment_id
                AND m.content_version=v.version WHERE m.post_id=:p AND m.capture_status='ready'
                ORDER BY v.comment_id"""),{"p":post}).all()
            job=CommentIngestionJob(workspace_id=workspace,connection_id=connection,post_id=post,
                execution_kind="analysis",sync_mode="history",status="awaiting_analysis",pages_fetched=1)
            db.add(job);db.flush()
            db.execute(text("""INSERT INTO analysis_runs(job_id,workspace_id,connection_id,post_id,profile,
                configuration_key,status,budget_approved) VALUES(:j,:w,:c,:p,'real',:key,'active',true)"""),
                {"j":job.id,"w":workspace,"c":connection,"p":post,"key":digest("offline-a2-fixture")})
            insert_batch(db,job,[tuple(m) for m in members],datetime.now(timezone.utc),lane="history",page_number=1)
            db.commit()
        tasks=[]
        for kind in ("image","gif","video"):
            task=claim_task(engine,kind,workspace_id=workspace,real_only=True)
            assert task is not None
            tasks.append(task)
            assert current_source(engine,task["id"],"wrong-owner") is None
            with prepare_media_source(engine,settings,task["id"],task["lease_owner"]) as (source,stream):
                assert source.kind==kind and stream.read()==payloads[kind][0]
        # Mock Responses inference over the real retained PNG and actual
        # decoder. No paid request, live model, real approval or user data.
        import json
        from uuid import uuid4
        from decimal import Decimal
        from app import a2_provider as a2
        from app.ai_results import current_results
        image_task=tasks[0]
        a2settings=settings.model_copy(update={"ai_a2_enabled":True,"ai_a2_data_transfer_approved":True,
            "ai_a2_decoder_isolation_approved":True,"ai_openai_api_key":"synthetic-media-key"})
        calls=[]
        def mock_provider(request):
            assert str(request.url)=="https://api.openai.com/v1/responses"
            body=json.loads(request.content)
            content=body["input"][1]["content"]
            data=json.loads(content[0]["text"])
            assert content[-1]["image_url"].startswith("data:image/jpeg;base64,")
            assert "storage_key" not in str(data) and body["store"] is False
            calls.append(data)
            output={"comment_id":data["comment_id"],"content_version":data["content_version"],"stage":"image",
                "language":"unknown","primary_label":"safe","labels":["safe"],"severity":"none",
                "explanation":"Mock visual fixture","coverage":"complete","requires_review":False,
                "uncertainty":"low","observations":[{"frame_index":0,"observation":"Blue square","visible_text":""}]}
            return httpx.Response(200,json={"id":"resp_"+uuid4().hex,"model":"fixture-visual","service_tier":"default",
                "status":"completed","usage":{"input_tokens":100,"input_tokens_details":{"cached_tokens":20},
                "output_tokens":40,"output_tokens_details":{"reasoning_tokens":0},"total_tokens":140},
                "output":[{"type":"message","role":"assistant","status":"completed",
                    "content":[{"type":"output_text","text":json.dumps(output)}]}]})
        factory=lambda:httpx.Client(transport=httpx.MockTransport(mock_provider))
        assert a2.execute_claimed_media(engine,a2settings,image_task["id"],image_task["lease_owner"],client_factory=factory)=="blocked"
        assert not calls
        with Session(engine) as db:
            j=db.execute(text("SELECT job_id FROM analysis_batches WHERE id=:b"),{"b":image_task["batch_id"]}).scalar_one()
            model=db.execute(text("""INSERT INTO model_registry(provider,model_id,revision,stage,capability_key,
                verification_source,verified_at,enabled) VALUES('openai','fixture-visual','fixture','image',:key,
                'synthetic CI only',now(),true) RETURNING id"""),{"key":digest("vision-fixture")}).scalar_one()
            price=db.execute(text("""INSERT INTO ai_price_catalog(model_revision_id,mode,currency,rates,markup_eligible,
                source,effective_at,verified_at) VALUES(:m,'online','USD',
                '{"input_tokens":"0.00001","cached_input_tokens":"0.000001","output_tokens":"0.00002"}',
                true,'synthetic fixture only',now(),now()) RETURNING id"""),{"m":model}).scalar_one()
            keys={"j":j,"w":workspace,"c":connection,"p":post,"m":model,"price":price,
                "prompt":a2.PROMPT_KEY,"policy":a2.POLICY_KEY,"extractor":a2.EXTRACTOR_KEY}
            db.execute(text("""INSERT INTO analysis_run_models(job_id,stage,model_revision_id,prompt_key,policy_key,extractor_key)
                VALUES(:j,'image',:m,:prompt,:policy,:extractor)"""),keys)
            db.execute(text("INSERT INTO ai_workspace_budgets(workspace_id,cap_usd,approved_at) VALUES(:w,10,now())"),keys)
            db.execute(text("""INSERT INTO ai_run_budgets(job_id,workspace_id,connection_id,post_id,cap_usd,approved_at)
                VALUES(:j,:w,:c,:p,10,now())"""),keys)
            db.execute(text("""INSERT INTO ai_a2_model_approvals(model_revision_id,price_id,prompt_key,policy_key,extractor_key,
                evaluation_artifact_hash,max_input_tokens,max_output_tokens,max_image_tokens_per_frame,approved_at,expires_at)
                VALUES(:m,:price,:prompt,:policy,:extractor,:artifact,32768,1024,2048,now(),now()+interval '1 hour')"""),
                {**keys,"artifact":digest("synthetic evaluation fixture")})
            db.commit()
        assert a2.execute_claimed_media(engine,a2settings,image_task["id"],image_task["lease_owner"],client_factory=factory)=="blocked"
        assert not calls
        with Session(engine) as db:
            owner=db.execute(text("SELECT user_id FROM workspace_memberships WHERE workspace_id=:w AND role='owner'"),keys).scalar_one()
            db.execute(text("""INSERT INTO ai_media_transfer_approvals(workspace_id,connection_id,provider,policy_key,
                approved_by,approved_at,expires_at) VALUES(:w,:c,'openai',:policy,:owner,now(),now()+interval '1 hour')"""),
                {**keys,"owner":owner})
            db.commit()
        assert a2.execute_claimed_media(engine,a2settings,image_task["id"],image_task["lease_owner"],client_factory=factory)=="completed"
        assert len(calls)==1
        with Session(engine) as db:
            result=current_results(db,workspace,connection,post,j,image_task["comment_id"])[0]
            assert result["payload"]["media_manifest"]["ocr_method"]=="model_visual_reading_unverified"
            assert result["payload"]["primary_label"]=="safe"
            cost=db.execute(text("SELECT total_usd FROM ai_cost_events WHERE task_id=:id"),{"id":image_task["id"]}).scalar_one()
            assert cost==Decimal("0.002106")
        # Scoped worker must wait for pending capture, not spend an attempt.
        from app.a2_worker import readiness,process_one_media_stage
        assert readiness(engine,a2settings)["a2_configured"]
        with Session(engine) as db:
            other_image=db.execute(text("""SELECT id,comment_id FROM processing_tasks WHERE batch_id=:b
                AND pool='image' AND id<>:first"""),{"b":image_task["batch_id"],"first":image_task["id"]}).mappings().one()
            db.execute(text("UPDATE comment_media SET capture_status='pending' WHERE comment_id=:id"),
                {"id":other_image["comment_id"]})
            db.commit()
        assert process_one_media_stage(engine,a2settings,workspace,j,"image",client_factory=factory)=="idle"
        with Session(engine) as db:
            assert db.execute(text("SELECT attempts FROM processing_tasks WHERE id=:id"),{"id":other_image["id"]}).scalar_one()==0
            db.execute(text("UPDATE comment_media SET capture_status='ready' WHERE comment_id=:id"),
                {"id":other_image["comment_id"]})
            db.commit()
        assert process_one_media_stage(engine,a2settings,workspace,j,"image",client_factory=factory)=="completed"
        assert len(calls)==2
        assert process_one_media_stage(engine,a2settings,workspace,j,"image",client_factory=factory)=="idle"
        # A retained object is inaccessible once the DB retention deadline passes.
        with Session(engine) as db:
            db.execute(text("UPDATE comment_media SET retention_until=now()-interval '1 day' WHERE post_id=:p"), {"p": post})
            db.commit()
        with Session(engine) as db:
            assert current_results(db,workspace,connection,post,j,image_task["comment_id"])==[]
        for task in tasks:
            with pytest.raises(StorageError):
                with prepare_media_source(engine,settings,task["id"],task["lease_owner"]):
                    pytest.fail("Expired media input")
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


def test_retirement_erases_only_verified_generation_on_real_s3(monkeypatch):
    from botocore.exceptions import ClientError
    from app.media_cleanup import process_asset
    url = urlsplit(os.environ.get("DATABASE_URL", ""))
    assert (url.hostname, url.username, url.path) == (
        "localhost", "safesphere_media_ci", "/safesphere_media_ci"
    ), "Refusing storage integration on a non-disposable database"
    settings=get_settings().model_copy(update={
        "comment_ingestion_enabled":True,
        "media_storage_enabled":True,"media_cleanup_enabled":True,
        "media_s3_endpoint":"http://127.0.0.1:9000","media_s3_allow_local_http":True,
        "media_s3_bucket":"safesphere-retirement-ci","media_s3_access_key":"media-ci-access",
        "media_s3_secret_key":"media-ci-secret-only","facebook_token_encryption_key":Fernet.generate_key().decode(),
    })
    monkeypatch.setattr(ingestion,"get_settings",lambda:settings)
    monkeypatch.setattr(stored_media,"get_settings",lambda:settings)
    engine=get_engine()
    store=PrivateStorage(settings)
    store.client.create_bucket(Bucket=store.bucket)
    client,workspace=account()
    try:
        connection,post=fixture_page(workspace,settings)
        with Session(engine) as db:
            db.get(SocialConnection,connection).retention_days=1
            db.commit()
        payload=base64.b64decode("R0lGODlhAgACAIEAAP8AAAAAAAAAAAAAACH/C05FVFNDQVBFMi4wAwEAAAAh+QQAFAAAACwAAAAAAgACAAAIBgABCAQQEAAh+QQBFAABACwAAAAAAgACAIEAAP8AAAAAAAAAAAAIBgABCAQQEAA7")
        sha=hashlib.sha256(payload).hexdigest()
        records=[{"id":"retirement-one","attachment":{"media_type":"gif","source_url":"https://scontent.fbcdn.net/synthetic"}}]
        monkeypatch.setattr(ingestion_worker,"fetch_comment_batch",lambda *a,**k:{"comments":records,"next_cursor":None})
        @contextmanager
        def download(source,kind):
            with BytesIO(payload) as stream:
                yield stream,sha,len(payload),"image/gif"
        assert client.post("/ingestion/jobs",json={"post_ids":[str(post)]},headers={"Origin":ORIGIN}).status_code==202
        assert ingestion_worker.process_one_page(engine,settings)
        assert process_one_media(engine,settings,downloader=download)
        with Session(engine) as db:
            row=db.execute(text("""SELECT a.id,a.storage_key,m.id AS media_id FROM media_assets a JOIN comment_media m ON m.asset_id=a.id
                WHERE a.workspace_id=:w AND a.connection_id=:c"""),{"w":workspace,"c":connection}).mappings().one()
            old=dict(row)
        # Provider must actually enforce the conditional deletion contract.
        with pytest.raises(ClientError) as wrong:
            store.client.delete_object(Bucket=store.bucket,Key=old["storage_key"],IfMatch='"00000000000000000000000000000000"')
        assert wrong.value.response["ResponseMetadata"]["HTTPStatusCode"]==412
        assert store._head(old["storage_key"]) is not None
        assert process_asset(engine,settings,workspace,connection,old["id"])=="blocked"
        with Session(engine) as db:
            db.execute(text("UPDATE media_assets SET created_at=now()-interval '2 days' WHERE id=:a"),{"a":old["id"]})
            db.execute(text("UPDATE comment_media SET retention_until=now()-interval '1 day' WHERE asset_id=:a"),{"a":old["id"]})
            db.commit()
        assert process_asset(engine,settings,workspace,connection,old["id"])=="retired"
        assert store._head(old["storage_key"]) is None
        assert client.get(f"/media/{old['media_id']}/content").status_code==404
        saved=client.get(f"/ingestion/posts/{post}/comments").json()["comments"]
        assert saved[0]["attachment"]["source_url"] is None
        # New occurrence of identical permitted bytes uses a fresh key, not a retired one.
        records.append({"id":"retirement-two","attachment":{"media_type":"gif","source_url":"https://scontent.fbcdn.net/synthetic2"}})
        assert client.post("/ingestion/jobs",json={"post_ids":[str(post)]},headers={"Origin":ORIGIN}).status_code==202
        assert ingestion_worker.process_one_page(engine,settings)
        assert process_one_media(engine,settings,downloader=download)
        with Session(engine) as db:
            fresh=db.execute(text("""SELECT storage_key FROM media_assets
                WHERE workspace_id=:w AND connection_id=:c AND status='ready'"""),
                {"w":workspace,"c":connection}).scalar_one()
        assert fresh!=old["storage_key"] and store._head(fresh) is not None
    finally:
        client.close()
