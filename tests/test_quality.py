"""Regression tests for the reported failures: broad questions ("name of the robot", "model", "features", "summary")
must retrieve the passages that contain the answer, and the assistant must work with no documents and survive provider outages."""
import httpx
import pytest
from conftest import SAMPLES, make_rm

from app.config import Settings
from app.llm import LLM, LLMError, build_endpoints

JETARM = SAMPLES / "Dossier_technique_JetArm_demo.pdf"


class CapturingLLM(LLM):
    """Records what the generator is given; returns a canned grounded answer."""
    available = property(lambda self: True)

    def __init__(self):
        super().__init__(Settings(_env_file=None))
        self.seen = []

    def complete(self, system, user, max_tokens=1200):
        if "technical assistant for robotics" in system or "precise technical assistant" in system or "RoboMind" in system:
            self.seen.append(user)
        return "Le robot s'appelle Hiwonder JetArm [1]."

    def complete_json(self, system, user, max_tokens=800):
        return {}


@pytest.fixture(scope="module")
def jet(tmp_path_factory):
    rm = make_rm(tmp_path_factory.mktemp("jet"), CapturingLLM())
    return rm


@pytest.mark.parametrize("q,must_contain", [
    ("quelle est le nom de robot et ses fonctionnalites", ["Nom du robot", "Fonctionnalités principales"]),
    ("quelle est le modele", ["Modèle"]),
    ("Quel est le nom du robot ?", ["Nom du robot", "Hiwonder JetArm"]),
    ("le modele et le nom est deja dans le document", ["Nom du robot"]),
])
def test_generator_receives_the_passages_that_contain_the_answer(jet, q, must_contain):
    jet.llm.seen.clear()
    r = jet.ask(q, "demo", persist=False)
    assert r["path"][-2:] == ["technical", "verification"], r["path"]            # never abstains on these
    prompt = jet.llm.seen[0]
    for needle in must_contain:
        assert needle in prompt, f"{needle!r} missing from the context sent to the LLM"
    assert any(s["doc_name"].startswith("Dossier_technique_JetArm") for s in r["sources"])


def test_summary_of_a_document_covers_all_its_sections(jet):
    jet.llm.seen.clear()
    doc = next(d for d in jet.store.list_documents("demo") if d["name"].startswith("Dossier_technique_JetArm"))
    r = jet.ask("resume le document", "demo", persist=False, doc_ids=[doc["doc_id"]])
    assert r["path"][-2:] == ["technical", "verification"]
    for needle in ["Présentation générale", "Fonctionnalités principales", "Caractéristiques techniques"]:
        assert needle in jet.llm.seen[0], needle


def test_offline_mode_answers_broad_questions_instead_of_refusing(tmp_path):
    rm = make_rm(tmp_path)
    r = rm.ask("Quel est le nom du robot ?", "demo", persist=False)
    assert "Hiwonder JetArm" in r["answer"] and r["path"][-1] == "verification"
    doc = next(d for d in rm.store.list_documents("demo") if d["name"].startswith("Dossier_technique_JetArm"))
    s = rm.ask("résume le document", "demo", persist=False, doc_ids=[doc["doc_id"]])
    assert s["path"][-1] == "verification" and "Fonctionnalités principales" in s["answer"]


def test_unanswerable_still_abstains_offline(tmp_path):
    rm = make_rm(tmp_path)
    assert rm.ask("Who won the football world cup in 2022?", "demo", persist=False)["path"][-1] == "insufficient"


# ---------------- assistant works with no documents ------------------------------------------------------------
def test_no_documents_without_llm_explains_how_to_proceed(tmp_path):
    rm = make_rm(tmp_path)
    for d in rm.store.list_documents("demo"):
        rm.delete_document("demo", d["doc_id"])
    r = rm.ask("Qu'est-ce qu'un servomoteur ?", "demo", persist=False)
    assert r["path"] == ["supervisor", "general"] and "Mes documents" in r["answer"] and r["sources"] == []


def test_no_documents_with_llm_answers_from_general_knowledge_and_says_so(tmp_path):
    llm = CapturingLLM()
    rm = make_rm(tmp_path, llm)
    for d in rm.store.list_documents("demo"):
        rm.delete_document("demo", d["doc_id"])
    r = rm.ask("What is a servo motor?", "demo", persist=False)
    assert r["path"] == ["supervisor", "general"] and r["generation_mode"] == "general" and r["sources"] == []
    assert r["steps"][-1]["key"] == "write"


# ---------------- provider failover ----------------------------------------------------------------------------
class Resp:
    def __init__(self, code, js=None, text=""):
        self.status_code, self._js, self.text = code, js or {}, text

    def json(self): return self._js

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("x", request=None, response=self)


def chain_settings(**kw):
    return Settings(_env_file=None, gemini_api_key="g1", gemini_api_key_2="g2", gemini_api_key_3="g3",
                    openrouter_api_key="or", mistral_api_key="mi", groq_api_key="gq", **kw)


def test_chain_order_and_skipping_unconfigured():
    names = [e.name for e in build_endpoints(chain_settings())]
    assert names == ["gemini", "gemini_2", "gemini_3", "openrouter", "mistral", "groq"]
    assert [e.name for e in build_endpoints(Settings(_env_file=None, mistral_api_key="x"))] == ["mistral"]
    assert build_endpoints(Settings(_env_file=None)) == []
    bases = {e.name: e.base for e in build_endpoints(chain_settings())}
    assert "generativelanguage.googleapis.com" in bases["gemini"] and "openrouter.ai" in bases["openrouter"] and "mistral.ai" in bases["mistral"]


def test_failover_to_next_provider_and_cooldown(monkeypatch):
    calls = []

    def fake(url, headers, json, timeout):
        calls.append(url)
        if "generativelanguage" in url:
            return Resp(429)
        if "openrouter" in url:
            return Resp(500)
        return Resp(200, {"choices": [{"message": {"content": "from mistral"}}]})
    monkeypatch.setattr(httpx, "post", fake)
    monkeypatch.setattr("time.sleep", lambda s: None)
    llm = LLM(chain_settings())
    assert llm.complete("s", "u") == "from mistral"
    assert [c.split("/")[2] for c in calls] == ["generativelanguage.googleapis.com"] * 3 + ["openrouter.ai", "api.mistral.ai"]
    calls.clear()
    assert llm.complete("s", "u") == "from mistral"      # failing providers are skipped during the cooldown
    assert [c.split("/")[2] for c in calls] == ["api.mistral.ai"]


def test_all_providers_down_raises_clean_error(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Resp(503))
    monkeypatch.setattr("time.sleep", lambda s: None)
    with pytest.raises(LLMError):
        LLM(chain_settings()).complete("s", "u")


def test_stream_fails_over_before_first_token(monkeypatch):
    import contextlib

    class S:
        def __init__(self, code, lines): self.status_code, self._l, self.text = code, lines, ""
        def read(self): pass
        def iter_lines(self): return iter(self._l)

    @contextlib.contextmanager
    def fake_stream(method, url, headers, json, timeout):
        yield S(500, []) if "generativelanguage" in url else S(200, ['data: {"choices":[{"delta":{"content":"ok "}}]}', 'data: {"choices":[{"delta":{"content":"done"}}]}', "data: [DONE]"])
    monkeypatch.setattr(httpx, "stream", fake_stream)
    assert "".join(LLM(chain_settings()).stream("s", "u")) == "ok done"
