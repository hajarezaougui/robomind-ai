#!/usr/bin/env bash
# Real-browser end-to-end tests against the production build, using throw-away data directories.
# Usage: scripts/e2e.sh        (needs: python deps installed, `npm ci` done in web/; set CHROME_PATH to use your own Chrome)
set -euo pipefail
cd "$(dirname "$0")/.."
(cd web && npm run build >/dev/null)
export EMBEDDING_BACKEND=hashing RERANKER_BACKEND=lexical
T=$(mktemp -d); trap 'kill $(jobs -p) 2>/dev/null || true; rm -rf "$T"' EXIT
wait_up() { for _ in $(seq 1 40); do curl -sf "$1/api/health" >/dev/null && return; sleep 1; done; echo "server $1 did not start"; exit 1; }

echo "== Scenario 1: offline mode (no LLM key)"
DATA_DIR=$T/a python -m uvicorn app.api.main:app --port 8770 --log-level warning & wait_up http://127.0.0.1:8770
(cd web && BASE=http://127.0.0.1:8770 npm run --silent e2e)

echo "== Scenario 2: Groq-protocol streaming against a local stub"
python tests/fake_llm_server.py 9911 0.25 & 
DATA_DIR=$T/b LLM_PROVIDER=groq LLM_API_KEY=local-test LLM_BASE_URL=http://127.0.0.1:9911/openai/v1 python -m uvicorn app.api.main:app --port 8771 --log-level warning & wait_up http://127.0.0.1:8771
(cd web && BASE=http://127.0.0.1:8771 npm run --silent e2e:llm)
echo "All end-to-end scenarios passed."
