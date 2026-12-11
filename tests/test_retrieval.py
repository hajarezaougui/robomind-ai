import pytest

from app.rag.retriever import MODES


@pytest.mark.parametrize("q,doc,phrase", [
    ("torque M8 base bolts", "RA200_maintenance_manual.txt", "24 N·m"),
    ("error E402 joint position deviation", "RA200_maintenance_manual.txt", "backlash"),
    ("NavBot stop field at 1.0 m/s", "NavBot_N5_troubleshooting.docx", "0.8 m"),
    ("courant de crête SM-40", "SM40_guide_servo_fr.pdf", "30 A"),
])
def test_top_hit(rm, q, doc, phrase):
    for mode in MODES:
        hits = rm.retriever.search(q, "demo", top_k=3, mode=mode)
        assert any(h.doc_name == doc and phrase in h.text for h in hits[:2]), mode


def test_pdf_page_metadata(rm):
    h = rm.retriever.search("F02 sous-tension du bus continu", "demo", top_k=1)[0]
    assert h.doc_name.endswith(".pdf") and h.page == 3 and 0 < h.relevance <= 1


def test_multi_query_and_empty(rm):
    assert rm.retriever.search(["payload RA-200", "couple de serrage"], "demo", top_k=5)
    assert rm.retriever.search("   ", "demo") == []


def test_delete_document_invalidates_index(tmp_path):
    from conftest import make_rm
    r = make_rm(tmp_path)
    doc = next(d for d in r.store.list_documents("demo") if d["name"].endswith(".txt"))
    assert r.retriever.search("payload RA-200", "demo", top_k=1)[0].doc_name == doc["name"]
    r.delete_document("demo", doc["doc_id"])
    assert all(h.doc_name != doc["name"] for h in r.retriever.search("payload RA-200", "demo", top_k=5))
