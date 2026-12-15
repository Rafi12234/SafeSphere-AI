import json
from types import SimpleNamespace
from uuid import uuid4
import httpx,pytest
from app import gemini_free_provider as g
from app.config import Settings,apply_profile

def settings():
    return apply_profile(Settings(_env_file=None,database_url="postgresql://fixture",jwt_secret="x"*32,
        safesphere_profile="hackathon",ai_real_provider="gemini_free",gemini_free_real_content_enabled=True,
        gemini_api_key="A"*32+","+"B"*32,ai_a2_decoder_isolation_approved=True,
        gemini_model="gemini-test",gemini_expected_model_version="gemini-test-001"))

def test_free_profile_and_real_comment_projection():
    s=settings();assert g.enabled(s) and s.ai_real_scheduler_enabled and not s.gemini_demo_enabled
    assert not g.enabled(s.model_copy(update={"safesphere_profile":"advanced"}))
    ident=str(uuid4());data={"comment_id":ident,"content_version":2,"text":"You are a rude person",
        "post_caption":"Private caption","parent_text":"Private parent","parent_missing":False,"context_truncated":False}
    body={"model":"gemini-test","input":[{"role":"system","content":"Classify"},{"role":"user","content":json.dumps(data)}],
        "tools":[],"store":False,"stream":False,"max_output_tokens":2048,"text":{"format":{"schema":{"type":"object"}}}}
    approval=SimpleNamespace(provider="gemini_free",revision="gemini-test-001",max_input_tokens=65536,max_output_tokens=2048)
    calls=[]
    def handler(req):
        calls.append(req)
        assert req.headers["x-goog-api-key"]=="A"*32
        raw=req.content.decode()
        assert ident not in raw and "Private caption" not in raw and "Private parent" not in raw and data["text"] in raw
        out=json.loads(json.loads(raw)["contents"][0]["parts"][0]["text"])
        return httpx.Response(200,json={"modelVersion":"gemini-test-001","responseId":"real-fixture-receipt","usageMetadata":{"promptTokenCount":10,"candidatesTokenCount":4,"totalTokenCount":14},
            "candidates":[{"finishReason":"STOP","content":{"parts":[{"text":json.dumps(out)}]}}]})
    rid,units,result=g.run(s,body,approval,client_factory=lambda:httpx.Client(transport=httpx.MockTransport(handler)))
    assert rid=="real-fixture-receipt" and result["comment_id"]==ident and result["content_version"]==2
    def quota(req):
        calls.append(req);return httpx.Response(429)
    with pytest.raises(ValueError):g.run(s,body,approval,client_factory=lambda:httpx.Client(transport=httpx.MockTransport(quota)))
    assert len(calls)==2
    data["text"]="Contact user@example.com";body["input"][1]["content"]=json.dumps(data)
    with pytest.raises(ValueError):g.project_content(body)
