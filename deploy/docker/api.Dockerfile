FROM python:3.12-slim

ARG APP_RELEASE_COMMIT=unknown
LABEL org.opencontainers.image.revision=$APP_RELEASE_COMMIT

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY server/requirements.txt .
RUN apt-get update && \
    apt-get install -y --no-install-recommends fonts-dejavu-core poppler-utils && \
    apt-get clean && \
    pip install --no-cache-dir -r requirements.txt

COPY server/ .
RUN groupadd --system app && \
    useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app && \
    mkdir -p /app/staticfiles && \
    chown -R app:app /app

USER app
EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60", "--access-logfile", "-", "--error-logfile", "-"]
