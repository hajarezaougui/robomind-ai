import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SAMPLES = ROOT / "data" / "sample_docs"

from app.config import Settings  # noqa: E402
from app.services import RoboMind  # noqa: E402


def make_rm(tmp_path, llm=None):
    s = Settings(data_dir=tmp_path, embedding_backend="hashing", reranker_backend="lexical", llm_provider="offline")
    rm = RoboMind(s, llm=llm)
    rm.store.create_collection("demo")
    for f in SAMPLES.iterdir():
        if f.suffix in (".txt", ".docx", ".pdf"):
            rm.ingest("demo", f.name, f.read_bytes())
    return rm


@pytest.fixture(scope="module")
def rm(tmp_path_factory):
    return make_rm(tmp_path_factory.mktemp("rm"))
