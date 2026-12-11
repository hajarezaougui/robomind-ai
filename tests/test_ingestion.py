import pytest
from conftest import SAMPLES

from app.ingestion.chunking import chunk_pages
from app.ingestion.loaders import IngestionError, Page, clean_text, load_document
from app.text_utils import detect_language, numbers, sentences


def test_load_all_formats():
    assert load_document(SAMPLES / "RA200_maintenance_manual.txt")[0].page is None
    pdf = load_document(SAMPLES / "SM40_guide_servo_fr.pdf")
    assert [p.page for p in pdf] == [1, 2, 3] and "courant de crête" in pdf[0].text
    docx = load_document(SAMPLES / "NavBot_N5_troubleshooting.docx")
    assert "WHEEL_SLIP" in docx[0].text and "LOC_LOST" in docx[0].text  # table content extracted


def test_errors(tmp_path):
    bad = tmp_path / "x.pdf"; bad.write_bytes(b"not a pdf")
    with pytest.raises(IngestionError): load_document(bad)
    bad2 = tmp_path / "x.docx"; bad2.write_bytes(b"not a docx")
    with pytest.raises(IngestionError): load_document(bad2)
    with pytest.raises(IngestionError): load_document(tmp_path / "x.xlsx")
    empty = tmp_path / "e.txt"; empty.write_text("   \n ")
    with pytest.raises(IngestionError): load_document(empty)


def test_clean_text():
    assert clean_text("foo-\nbar  baz\x00\n\n\n\nqux") == "foobar baz\n\nqux"


def test_chunking_keeps_pages_sections_and_size():
    pages = load_document(SAMPLES / "SM40_guide_servo_fr.pdf")
    chunks = chunk_pages(pages, 300, 50)
    assert {c.page for c in chunks} == {1, 2, 3}
    assert all(len(c.text) <= 300 + 90 for c in chunks)  # heading may be prepended
    assert not any("\\n" in c.text for c in chunks)
    assert any("Codes de défaut" in c.section or "5. Codes" in c.section for c in chunks if c.page == 3)


def test_sentence_splitting_rejoins_wraps_and_keeps_numbered_headings():
    out = sentences("3. Localization Problems\nThe laser axis is\nwrapped here. Next one.")
    assert out == ["3. Localization Problems", "The laser axis is wrapped here.", "Next one."]


def test_numbers_and_language():
    assert numbers("24 N·m, 0,03 mm [1]") == ["24", "0.03"]
    assert detect_language("Quel est le couple de serrage ?") == "fr"
    assert detect_language("What is the torque?") == "en"
