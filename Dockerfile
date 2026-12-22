# Agent Hub in one image: the UI, the run records, the model gateway and the example agents.
#   docker build -t agent-hub .
#   docker run -p 127.0.0.1:8100:8100 -v agent-hub-data:/data agent-hub      → http://localhost:8100/ui/
# Add models in Settings › Models (Ollama on this machine: http://host.docker.internal:11434/v1).
FROM node:22-slim AS ui
WORKDIR /build/ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci
COPY plugin-api /build/plugin-api
COPY ui ./
RUN npm run build

FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

# Dependencies first (cached while only the code changes)
COPY pyproject.toml uv.lock ./
COPY hub/pyproject.toml hub/
COPY sdk/python/pyproject.toml sdk/python/
RUN uv sync --frozen --no-dev --all-packages --no-install-workspace

COPY hub ./hub
COPY sdk ./sdk
COPY examples ./examples
COPY --from=ui /build/hub/src/agenthub/ui_dist ./hub/src/agenthub/ui_dist
RUN uv sync --frozen --no-dev --all-packages

ENV PYTHONPATH=/app HUB_HOST=0.0.0.0 HUB_PORT=8100 HUB_DATA=/data HUB_EXAMPLES=1
VOLUME /data
EXPOSE 8100
CMD ["/app/.venv/bin/agent-hub"]
