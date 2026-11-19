# DRAFT: not built or tested yet (Docker is not installed on the development laptop).
# Runs the TrustDesk CLI on Linux, where Smart App Control workarounds are not needed.
# The model is reached over the network (an Ollama container or an API key), not baked in.
#
#   docker build -t trustdesk .
#   docker run --rm -v "$PWD/data:/app/data" trustdesk search "Is data encrypted at rest?"
#
# To reach Ollama on the host, set llm.ollama_url in config/settings.yaml to
# http://host.docker.internal:11434 before building (or mount a config file).

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1
RUN pip install --no-cache-dir uv
WORKDIR /app

# Dependencies first, for layer caching.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra api --no-install-project

COPY src ./src
COPY config ./config
RUN uv sync --frozen --no-dev --extra api

# Run as a non-root user; data/ is mounted at runtime and never baked into the image.
RUN useradd --create-home app && mkdir -p /app/data && chown -R app /app
USER app

ENTRYPOINT ["uv", "run", "--no-sync", "python", "-m", "trustdesk"]
CMD ["--help"]
