"""Provider-agnostic LLM client with automatic failover. Configuration comes only from environment variables.

Endpoints are tried in order (see LLM_CHAIN). A provider that errors is skipped for COOLDOWN seconds so one outage or
rate limit doesn't slow every request. Gemini, OpenRouter, Mistral, Groq, OpenAI, Ollama and vLLM all use the
OpenAI chat-completions protocol; Anthropic uses its own Messages API."""
import json
import logging
import re
import threading
import time
from dataclasses import dataclass

import httpx

from .config import Settings

log = logging.getLogger(__name__)
DEFAULT_MODELS = {"anthropic": "claude-haiku-5-5", "openai": "gpt-4o-mini", "groq": "llama-3.3-70b-versatile"}
DEFAULT_BASE = {"anthropic": "https://api.anthropic.com", "openai": "https://api.openai.com/v1", "groq": "https://api.groq.com/openai/v1",
                "gemini": "https://generativelanguage.googleapis.com/v1beta/openai", "openrouter": "https://openrouter.ai/api/v1",
                "mistral": "https://api.mistral.ai/v1"}
COOLDOWN = 60.0


class LLMError(RuntimeError):
    pass


@dataclass(frozen=True)
class Endpoint:
    name: str       # e.g. "gemini_2"
    kind: str       # "openai" (chat-completions protocol) | "anthropic"
    base: str
    key: str
    model: str


def build_endpoints(s: Settings) -> list[Endpoint]:
    out: list[Endpoint] = []
    # legacy single-provider settings (LLM_PROVIDER / LLM_API_KEY / LLM_MODEL / LLM_BASE_URL) come first when set
    prov = s.llm_provider.lower()
    if prov in ("anthropic", "groq", "openai", "gemini", "openrouter", "mistral"):
        has = bool(s.llm_api_key) or (prov == "openai" and bool(s.llm_base_url))
        if has:
            out.append(Endpoint(prov, "anthropic" if prov == "anthropic" else "openai", (s.llm_base_url or DEFAULT_BASE[prov]).rstrip("/"),
                                s.llm_api_key, s.llm_model or DEFAULT_MODELS.get(prov, "")))
    table = {"gemini": (s.gemini_api_key, s.gemini_model), "gemini_2": (s.gemini_api_key_2, s.gemini_model_2),
             "gemini_3": (s.gemini_api_key_3, s.gemini_model_3), "openrouter": (s.openrouter_api_key, s.openrouter_model),
             "mistral": (s.mistral_api_key, s.mistral_model), "groq": (s.groq_api_key, s.groq_model)}
    for name in (n.strip() for n in s.llm_chain.split(",") if n.strip()):
        key, model = table.get(name, ("", ""))
        if key and model:
            out.append(Endpoint(name, "openai", DEFAULT_BASE[name.split("_")[0]], key, model))
    seen, uniq = set(), []
    for e in out:  # same provider+key+model twice (legacy + chain) must not be tried twice
        if (e.base, e.key, e.model) not in seen:
            seen.add((e.base, e.key, e.model)); uniq.append(e)
    return uniq


class LLM:
    def __init__(self, s: Settings):
        self.s = s
        self.endpoints = build_endpoints(s)
        self._down: dict[str, float] = {}
        self._lock = threading.Lock()
        self.provider = self.endpoints[0].name if self.endpoints else s.llm_provider.lower()
        self.model = self.endpoints[0].model if self.endpoints else ""

    @property
    def available(self) -> bool:
        return bool(self.endpoints)

    @property
    def label(self) -> str:
        return " → ".join(f"{e.name}:{e.model}" for e in self.endpoints) if self.endpoints else "offline (extractive fallback)"

    def _order(self) -> list[Endpoint]:
        now = time.time()
        with self._lock:
            up = [e for e in self.endpoints if self._down.get(e.name, 0) <= now]
        return up or list(self.endpoints)  # everything cooling down: try anyway rather than fail outright

    def _mark_down(self, e: Endpoint):
        with self._lock:
            self._down[e.name] = time.time() + COOLDOWN

    @staticmethod
    def _request(e: Endpoint, system: str, user: str, max_tokens: int, temperature: float, stream: bool):
        if e.kind == "anthropic":
            url, headers = e.base + "/v1/messages", {"x-api-key": e.key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
            body = {"model": e.model, "max_tokens": max_tokens, "temperature": temperature, "system": system,
                    "messages": [{"role": "user", "content": user}], **({"stream": True} if stream else {})}
            extract = lambda j: "".join(b.get("text", "") for b in j["content"])
            delta = lambda j: j["delta"].get("text", "") if j.get("type") == "content_block_delta" else ""
        else:
            url, headers = e.base + "/chat/completions", {"content-type": "application/json"}
            if e.key:
                headers["authorization"] = f"Bearer {e.key}"
            body = {"model": e.model, "max_tokens": max_tokens, "temperature": temperature,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    **({"stream": True} if stream else {})}
            extract = lambda j: j["choices"][0]["message"]["content"] or ""
            delta = lambda j: ((j["choices"][0].get("delta") or {}).get("content") or "") if j.get("choices") else ""
        return url, headers, body, extract, delta

    def _complete_one(self, e: Endpoint, system: str, user: str, max_tokens: int, attempts: int) -> str:
        url, headers, body, extract, _ = self._request(e, system, user, max_tokens, self.s.llm_temperature, False)
        last = None
        for attempt in range(attempts):
            try:
                r = httpx.post(url, headers=headers, json=body, timeout=self.s.llm_timeout)
                if r.status_code in (429, 500, 502, 503, 529):
                    last = f"HTTP {r.status_code}"
                    if attempt + 1 < attempts:
                        time.sleep(1.5 * (attempt + 1))
                    continue
                r.raise_for_status()
                text = extract(r.json()).strip()
                if not text:
                    raise LLMError("empty response")
                return text
            except httpx.HTTPStatusError as ex:
                raise LLMError(f"LLM request failed: HTTP {ex.response.status_code} {ex.response.text[:200]}") from ex
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as ex:
                last = f"{type(ex).__name__}: {ex}"
                if attempt + 1 < attempts:
                    time.sleep(1.0)
        raise LLMError(f"LLM request failed after retries ({last}).")

    def complete(self, system: str, user: str, max_tokens: int = 1200) -> str:
        if not self.available:
            raise LLMError("No LLM configured (set GEMINI_API_KEY / LLM_API_KEY).")
        order, last = self._order(), None
        for e in order:
            try:
                return self._complete_one(e, system, user, max_tokens, 3 if len(order) == 1 else 1)
            except LLMError as ex:
                last = ex
                self._mark_down(e)
                log.warning("LLM provider %s failed (%s); trying next", e.name, str(ex)[:120])
        raise last or LLMError("LLM unavailable")

    def stream(self, system: str, user: str, max_tokens: int = 1200):
        """Yields text deltas. Fails over to the next provider if one fails BEFORE producing text."""
        if not self.available:
            raise LLMError("No LLM configured (set GEMINI_API_KEY / LLM_API_KEY).")
        last = None
        for e in self._order():
            url, headers, body, _, delta = self._request(e, system, user, max_tokens, self.s.llm_temperature, True)
            started = False
            try:
                with httpx.stream("POST", url, headers=headers, json=body, timeout=self.s.llm_timeout) as r:
                    if r.status_code >= 400:
                        r.read()
                        raise LLMError(f"LLM request failed: HTTP {r.status_code} {r.text[:200]}")
                    for line in r.iter_lines():
                        if not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        if payload == "[DONE]":
                            break
                        try:
                            text = delta(json.loads(payload))
                        except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                            continue
                        if text:
                            started = True
                            yield text
                if started:
                    return
                raise LLMError("empty stream")
            except (httpx.HTTPError, LLMError) as ex:
                if started:
                    raise LLMError(f"LLM stream interrupted: {type(ex).__name__}") from ex
                last = ex if isinstance(ex, LLMError) else LLMError(f"LLM stream failed: {type(ex).__name__}: {ex}")
                self._mark_down(e)
                log.warning("LLM provider %s stream failed (%s); trying next", e.name, str(last)[:120])
        raise last or LLMError("LLM unavailable")

    def complete_json(self, system: str, user: str, max_tokens: int = 800) -> dict:
        text = self.complete(system + "\nReturn ONLY a valid JSON object, no prose, no code fences.", user, max_tokens)
        m = re.search(r"\{.*\}", text, re.S)
        try:
            return json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError as e:
            raise LLMError(f"LLM returned invalid JSON: {text[:120]}") from e
