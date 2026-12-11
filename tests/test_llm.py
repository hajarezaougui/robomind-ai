import httpx
import pytest

from app.config import Settings
from app.llm import LLM, LLMError


class Resp:
    def __init__(self, code, js=None, text=""):
        self.status_code, self._js, self.text = code, js or {}, text

    def json(self): return self._js

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("x", request=None, response=self)


def test_offline_by_default_and_never_hardcoded_key():
    llm = LLM(Settings(_env_file=None))
    assert not llm.available
    with pytest.raises(LLMError): llm.complete("s", "u")


def test_anthropic_request_shape(monkeypatch):
    seen = {}
    def fake(url, headers, json, timeout):
        seen.update(url=url, headers=headers, body=json); return Resp(200, {"content": [{"type": "text", "text": " hi "}]})
    monkeypatch.setattr(httpx, "post", fake)
    llm = LLM(Settings(llm_provider="anthropic", llm_api_key="k", llm_model="m1", _env_file=None))
    assert llm.complete("sys", "usr") == "hi"
    assert seen["url"] == "https://api.anthropic.com/v1/messages" and seen["headers"]["x-api-key"] == "k"
    assert seen["body"]["system"] == "sys" and seen["body"]["model"] == "m1"


def test_openai_compatible_local_server_needs_no_key(monkeypatch):
    seen = {}
    def fake(url, headers, json, timeout):
        seen.update(url=url, headers=headers, body=json); return Resp(200, {"choices": [{"message": {"content": '{"a": 1}'}}]})
    monkeypatch.setattr(httpx, "post", fake)
    llm = LLM(Settings(llm_provider="openai", llm_base_url="http://localhost:11434/v1", llm_model="llama3", _env_file=None))
    assert llm.available and llm.complete_json("s", "u") == {"a": 1}
    assert seen["url"] == "http://localhost:11434/v1/chat/completions" and "authorization" not in seen["headers"]


def test_retries_then_fails_cleanly(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    calls = []
    monkeypatch.setattr(httpx, "post", lambda *a, **k: calls.append(1) or Resp(429))
    llm = LLM(Settings(llm_provider="anthropic", llm_api_key="k", _env_file=None))
    with pytest.raises(LLMError): llm.complete("s", "u")
    assert len(calls) == 3


def test_auth_error_not_retried(monkeypatch):
    calls = []
    monkeypatch.setattr(httpx, "post", lambda *a, **k: calls.append(1) or Resp(401, text="bad key"))
    with pytest.raises(LLMError, match="401"):
        LLM(Settings(llm_provider="openai", llm_api_key="k", _env_file=None)).complete("s", "u")
    assert len(calls) == 1


def test_llm_failure_falls_back_to_extractive(tmp_path, monkeypatch):
    from conftest import make_rm
    monkeypatch.setattr("time.sleep", lambda s: None)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Resp(503))
    rm = make_rm(tmp_path, LLM(Settings(llm_provider="anthropic", llm_api_key="k", _env_file=None)))
    r = rm.ask("What is the torque for M8 base bolts?", "demo", persist=False)
    assert r["generation_mode"] == "extractive" and "24" in r["answer"]
