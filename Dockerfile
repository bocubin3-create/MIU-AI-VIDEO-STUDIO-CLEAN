FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# The original project archive is kept in the repository root.
COPY MIU_AI_VIDEO_STUDIO_PRO_CLEAN_START_v1_1*.zip /tmp/miu-source.zip
RUN mkdir -p /tmp/miu /app/data /app/media \
    && unzip -q /tmp/miu-source.zip -d /tmp/miu \
    && test -d /tmp/miu/MIU_CLEAN_START/backend \
    && cp -a /tmp/miu/MIU_CLEAN_START/backend/. /app/ \
    && rm -rf /tmp/miu /tmp/miu-source.zip \
    && pip install --no-cache-dir -r /app/requirements.txt \
    && useradd --system --uid 10001 --create-home miu \
    && chown -R miu:miu /app

ENV ENVIRONMENT=production \
    DATABASE_URL=sqlite:////app/data/miu.db \
    MEDIA_DIR=/app/media

USER miu

EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
