import os,json
from uuid import uuid4
import pytest,httpx
from sqlalchemy import text
from sqlalchemy.orm import Session
from cryptography.fernet import Fernet
from app import mcp_tools,a5_api,a5_copilot,a5_provider
from app.config import get_settings
from app.db import get_engine
from test_ingestion_integration import account,fixture_page,ORIGIN

def test_a5_output_cannot_invent_refs_or_actions():
    assert a5_provider.validate({"indices":[0],"focus":["review_evidence"]},1)["indices"]==[0]
    for value in ({"indices":[1],"focus":["review_evidence"]},{"indices":[True],"focus":["review_evidence"]},
                  {"indices":[0],"focus":["send_report"]},{"indices":[0],"focus":["review_evidence"],"action":"send"}):
        with pytest.raises(ValueError):a5_provider.validate(value,1)
    assert a5_copilot.model_cards([{"id":"private","text":"untrusted","author_display_name":"private","source_url":"private"}])==[{"text":"untrusted"}]

@pytest.mark.skipif(os.getenv("SAFESPHERE_RUN_DB_TESTS")!="1",reason="Disposable PostgreSQL required")
def test_local_turn_scope_idempotency_stale_and_paid_gate(monkeypatch):
    s=get_settings().model_copy(update={"ai_mcp_enabled":True,"ai_copilot_enabled":True,"facebook_token_encryption_key":Fernet.generate_key().decode()})
    monkeypatch.setattr(mcp_tools,"get_settings",lambda:s);monkeypatch.setattr(a5_api,"get_settings",lambda:s)
    client,w=account();other,ow=account();c,p=fixture_page(w,s);fixture_page(ow,s)
    with Session(get_engine()) as db:
        db.execute(text("UPDATE social_connections SET retention_days=7 WHERE id=:id"),{"id":c});db.commit()
    req={"request_id":str(uuid4()),"server":"social","tool":"list_posts","arguments":{},"question":"Which posts are stored?","mode":"local"}
    path="/copilot/turns"
    assert client.get("/copilot/availability").json()["ai"] is False
    assert client.post(path,json={**req,"mode":"ai","max_charge_usd":"1"},headers={"Origin":ORIGIN}).status_code==409
    result=client.post(path,json=req,headers={"Origin":ORIGIN});assert result.status_code==202,result.text
    ident=result.json()["id"]
    assert client.post(path,json=req,headers={"Origin":ORIGIN}).json()["id"]==ident
    assert other.get(path+"/"+ident).status_code==404
    assert a5_copilot.process_one(get_engine(),s)=="ready"
    answer=client.get(path+"/"+ident);assert answer.status_code==200,answer.text
    assert answer.json()["references"][0]["id"]==str(p)
    with Session(get_engine()) as db:
        assert db.execute(text("SELECT question IS NULL FROM a5_turns WHERE id=:id"),{"id":ident}).scalar_one()
        db.execute(text("UPDATE social_posts SET caption='changed' WHERE id=:id"),{"id":p});db.commit()
    assert client.get(path+"/"+ident).status_code==409
    client.close();other.close()
