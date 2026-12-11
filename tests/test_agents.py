from conftest import make_rm

from app.llm import LLM


def test_smalltalk_skips_retrieval(rm):
    r = rm.ask("Hello", "demo", persist=False)
    assert r["path"] == ["supervisor", "smalltalk"] and r["sources"] == []


def test_lookup_path_skips_analysis(rm):
    r = rm.ask("What is the torque for M8 base bolts?", "demo", persist=False)
    assert r["path"] == ["supervisor", "rag", "technical", "verification"]
    assert "24" in r["answer"] and r["sources"][0]["cited"] and r["sources"][0]["doc_name"].startswith("RA200")


def test_analytical_path_uses_analysis(rm):
    r = rm.ask("Why does error E402 happen and how can I fix it?", "demo", persist=False)
    assert r["path"] == ["supervisor", "rag", "analysis", "technical", "verification"]


def test_abstains_without_evidence(rm):
    r = rm.ask("Who won the football world cup in 2022?", "demo", persist=False)
    assert r["path"] == ["supervisor", "rag", "insufficient"] and r["confidence"] == 0 and "couldn't find" in r["answer"]


def test_french_question_gets_french_answer(rm):
    r = rm.ask("Quelle est la température de coupure du SM-40 ?", "demo", persist=False)
    assert r["language"] == "fr" and r["answer"].startswith("D'après") and "85" in r["answer"]


def test_unknown_identifier_is_flagged(rm):
    r = rm.ask("What is the torque for M10 flange bolts on the RA-200?", "demo", persist=False)
    assert "M10" in r["answer"] and "ℹ" in r["answer"]


class FakeLLM(LLM):
    """Scripted LLM: plans nothing, returns queued answers; used to exercise the verifier loop deterministically."""
    def __init__(self, s, answers):
        super().__init__(s); self.answers = list(answers); self.calls = 0

    available = property(lambda self: True)

    def complete(self, system, user, max_tokens=1200):
        if "technical assistant for robotics" in system:
            self.calls += 1
            return self.answers.pop(0)
        return "notes"

    def complete_json(self, system, user, max_tokens=800):
        return {}


def test_verifier_catches_invented_number_and_revises(tmp_path):
    from app.config import Settings
    llm = FakeLLM(Settings(), ["Base mounting bolts M8 must be tightened to 40 N·m [1].",
                               "Base mounting bolts M8 must be tightened to 24 N·m [1]."])
    r = make_rm(tmp_path, llm).ask("What is the torque for M8 base bolts?", "demo", persist=False)
    assert r["path"].count("technical") == 2 and r["path"][-1] == "verification"
    assert "24" in r["answer"] and "40" not in r["answer"] and r["generation_mode"] == "llm"


def test_unfixable_hallucination_is_labelled(tmp_path):
    from app.config import Settings
    llm = FakeLLM(Settings(), ["Base mounting bolts M8 must be tightened to 40 N·m [1]."] * 2)
    r = make_rm(tmp_path, llm).ask("What is the torque for M8 base bolts?", "demo", persist=False)
    assert "could not be verified" in r["answer"] and r["claims"][0]["supported"] is False
    assert "40" in r["claims"][0]["note"]


def test_unrelated_short_question_after_relevant_one_still_abstains(tmp_path):
    rm = make_rm(tmp_path)
    first = rm.ask("What is the torque for M8 base bolts on the RA-200?", "demo")
    r = rm.ask("Who won the 2022 world cup?", "demo", conversation_id=first["conversation_id"])
    assert r["path"][-1] == "insufficient"
    follow = rm.ask("and for M6?", "demo", conversation_id=first["conversation_id"])
    assert "10" in follow["answer"] and follow["path"][-1] == "verification"


def test_entity_matches_but_attribute_missing_is_flagged(rm):
    r = rm.ask("What is the IP protection rating of the NavBot N5?", "demo", persist=False)
    assert ("ℹ" in r["answer"] or "⚠" in r["answer"]) and r["confidence"] < 0.5
    assert "IP54" not in r["answer"]  # IP54 belongs to the RA-200, not the NavBot
    ok = rm.ask("What is the stop field of the NavBot at 1.0 m/s?", "demo", persist=False)
    assert "ℹ" not in ok["answer"] and "⚠" not in ok["answer"]


def test_verifier_rejects_claim_cited_from_wrong_product(tmp_path):
    from app.config import Settings
    llm = FakeLLM(Settings(), [])
    rm = make_rm(tmp_path, llm)
    q = "What is the protection rating of the NavBot N5?"
    n = next(i for i, h in enumerate(rm.retriever.search(q, "demo", top_k=5), 1) if h.doc_name.startswith("RA200"))
    llm.answers = [f"The NavBot N5 protection rating is IP54 [{n}]."] * 2   # cites the RA-200 passage
    r = rm.ask(q, "demo", persist=False)
    bad = [c for c in r["claims"] if not c["supported"]]
    assert bad and "never mentions" in bad[0]["note"] and "could not be verified" in r["answer"]


def test_confidence_not_dragged_down_by_unrelated_extra_passages(tmp_path):
    from app.config import Settings
    llm = FakeLLM(Settings(), ["Base mounting bolts M8 must be tightened to 24 N·m [1]."])
    r = make_rm(tmp_path, llm).ask("What is the torque for M8 base bolts?", "demo", persist=False)
    assert len(r["sources"]) >= 4 and r["confidence_label"] == "high" and r["unverified"] == 0
