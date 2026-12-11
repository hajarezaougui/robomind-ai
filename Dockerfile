# ---- 1) build the React app -------------------------------------------------------------------
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---- 2) API + built UI in one small runtime image ----------------------------------------------
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 DATA_DIR=/data HF_HOME=/data/hf FRONTEND_DIST=/app/web/dist
# CPU-only torch keeps the image ~1 GB smaller than the default CUDA wheels
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
COPY data/evaluation ./data/evaluation
COPY data/sample_docs ./data/sample_docs
COPY --from=web /web/dist ./web/dist
RUN useradd --create-home --uid 10001 robomind && mkdir -p /data && chown -R robomind /data
USER robomind
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=5 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
