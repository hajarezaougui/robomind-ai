"""Central configuration. Every value can be overridden with an environment variable (see .env.example)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_dir: Path = Path("data/store")

    # Embeddings / reranking. "auto" = use Sentence Transformers if installed and the model is
    # loadable, otherwise fall back to the offline hashing embedder / lexical reranker.
    embedding_backend: str = "auto"  # auto | sentence-transformers | hashing
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    reranker_backend: str = "auto"  # auto | cross-encoder | lexical
    reranker_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

    # LLM. provider: groq | anthropic | openai (any OpenAI-compatible server, incl. Ollama/vLLM) | offline
    llm_provider: str = "offline"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_temperature: float = 0.1

    # Failover chain (tried in this order; entries without an API key are skipped). All are OpenAI-compatible endpoints.
    llm_chain: str = "gemini,gemini_2,gemini_3,openrouter,mistral,groq"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_api_key_2: str = ""
    gemini_model_2: str = "gemini-2.5-flash-lite"
    gemini_api_key_3: str = ""
    gemini_model_3: str = "gemini-2.0-flash"
    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3.3-70b-instruct:free"
    mistral_api_key: str = ""
    mistral_model: str = "mistral-small-latest"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    llm_timeout: int = 60

    # Retrieval
    chunk_size: int = 900
    chunk_overlap: int = 150
    top_k: int = 5
    candidate_k: int = 20
    min_relevance: float = 0.30  # below this best-chunk score the system abstains
    support_threshold: float = 0.60  # claim-level support needed to count as "supported"

    max_upload_mb: int = 25
    # Web app
    frontend_dist: Path = Path("web/dist")
    access_code: str = ""  # if set, the API requires this code (single shared workspace password)
    cors_origins: str = "http://localhost:5173"  # comma-separated; only needed when the UI is served from another origin


@lru_cache
def get_settings() -> Settings:
    return Settings()
