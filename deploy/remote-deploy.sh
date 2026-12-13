#!/usr/bin/env bash
set -Eeuo pipefail

TARGET="${1:-}"
MODE="${2:-domain}"
SYNC_OFFICIAL_DATA="${3:-0}"
RELEASE_COMMIT="${4:-}"
if [[ "$MODE" == "domain" ]]; then
  if [[ ! "$TARGET" =~ ^([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$ ]] ||
    [[ "$TARGET" =~ \.(example|test|invalid|localhost)$ ]]; then
    echo "ERROR: proporciona un dominio DNS público válido." >&2
    exit 2
  fi
elif [[ "$MODE" == "ip" ]]; then
  if [[ ! "$TARGET" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
    echo "ERROR: proporciona una dirección IPv4 válida." >&2
    exit 2
  fi
  IFS=. read -r -a OCTETOS <<<"$TARGET"
  for octeto in "${OCTETOS[@]}"; do
    if ((10#$octeto > 255)); then
      echo "ERROR: proporciona una dirección IPv4 válida." >&2
      exit 2
    fi
  done
else
  echo "ERROR: el modo debe ser domain o ip." >&2
  exit 2
fi
if [[ ! "$SYNC_OFFICIAL_DATA" =~ ^[01]$ ]]; then
  echo "ERROR: SYNC_OFFICIAL_DATA debe ser 0 o 1." >&2
  exit 2
fi
if [[ ! "$RELEASE_COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
  echo "ERROR: proporciona el hash completo del commit que se va a desplegar." >&2
  exit 2
fi

APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$APP_DIR/deploy/.env.production"
COMPOSE_FILE="$APP_DIR/deploy/compose.production.yml"
IP_COMPOSE_FILE="$APP_DIR/deploy/compose.ip-https.yml"
BACKUP_DIR="$APP_DIR/deploy/backups"
XLS_FILE="$APP_DIR/doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx"
PDF_FILE="$APP_DIR/doc/data_font/Acuerdo de adopción Integral Municipal.pdf"

if [[ "$SYNC_OFFICIAL_DATA" == "1" ]] && { [[ ! -f "$XLS_FILE" ]] || [[ ! -f "$PDF_FILE" ]]; }; then
  echo "ERROR: faltan el XLS o el PDF municipal; no se modificó la base de datos." >&2
  exit 2
fi

if ! sudo -n true 2>/dev/null; then
  echo "ERROR: la cuenta remota necesita sudo sin interacción para instalar Docker y ejecutar Compose." >&2
  exit 1
fi

if ! sudo -n docker compose version >/dev/null 2>&1; then
  sudo -n apt-get update
  sudo -n apt-get install -y ca-certificates curl openssl docker.io docker-compose-v2
fi
sudo -n systemctl enable --now docker
sudo -n docker compose version >/dev/null

if [[ -f "$ENV_FILE" ]]; then
  CURRENT_DOMAIN="$(sed -n 's/^DOMAIN=//p' "$ENV_FILE" | head -n 1)"
  if [[ "$MODE" == "domain" && "$CURRENT_DOMAIN" != "$TARGET" ]]; then
    echo "ERROR: DOMAIN no coincide con la configuración persistente. Actualiza el archivo de entorno de forma segura antes de cambiar el dominio." >&2
    exit 1
  fi
else
  umask 077
  DEMO_MODE=0
  if [[ "$MODE" == "ip" && "$SYNC_OFFICIAL_DATA" == "0" ]]; then
    DEMO_MODE=1
  fi
  {
    printf 'DOMAIN=%s\n' "$TARGET"
    printf 'DJANGO_DEBUG=0\n'
    printf 'DJANGO_SECRET_KEY=%s\n' "$(openssl rand -hex 48)"
    printf 'DJANGO_ALLOWED_HOSTS=%s\n' "$TARGET"
    printf 'DJANGO_CSRF_TRUSTED_ORIGINS=https://%s\n' "$TARGET"
    printf 'DB_ENGINE=postgresql\nDB_NAME=tramites\nDB_USER=tramites\n'
    printf 'DB_PASSWORD=%s\nDB_HOST=db\nDB_PORT=5432\n' "$(openssl rand -hex 32)"
    printf 'CATALOGO_DATOS_DEMO=%s\n' "$DEMO_MODE"
  } > "$ENV_FILE"
fi
chmod 600 "$ENV_FILE"
install -d -m 700 "$BACKUP_DIR"

compose() {
  if [[ "$MODE" == "ip" ]]; then
    sudo -n env PUBLIC_IP="$TARGET" APP_RELEASE_COMMIT="$RELEASE_COMMIT" docker compose \
      --env-file "$ENV_FILE" -f "$COMPOSE_FILE" -f "$IP_COMPOSE_FILE" "$@"
  else
    sudo -n env APP_RELEASE_COMMIT="$RELEASE_COMMIT" docker compose \
      --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
  fi
}

compose config --quiet
compose build api web
compose up -d db

READY=0
for attempt in $(seq 1 60); do
  if compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 2
done
if [[ "$READY" != 1 ]]; then
  compose logs --tail=80 db
  echo "ERROR: PostgreSQL no respondió a tiempo." >&2
  exit 1
fi

BACKUP_FILE="$BACKUP_DIR/pre-deploy-$(date -u +%Y%m%dT%H%M%S.%N).sql.gz"
if compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null 2>&1; then
  if ! compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$BACKUP_FILE"; then
    rm -f -- "$BACKUP_FILE"
    echo "ERROR: no fue posible respaldar la base de datos; se cancelaron las migraciones." >&2
    exit 1
  fi
  chmod 600 "$BACKUP_FILE"
fi

compose run --rm api python manage.py migrate --noinput
compose run --rm api python manage.py collectstatic --noinput
if [[ "$SYNC_OFFICIAL_DATA" == "1" ]]; then
  echo "Validando fuentes oficiales con una simulación sin cambios persistentes..."
  compose run --rm --volume "$APP_DIR/doc/data_font:/app/doc/data_font:ro" api \
    python manage.py sincronizar_fuentes_oficiales \
    "/app/doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx" \
    "/app/doc/data_font/Acuerdo de adopción Integral Municipal.pdf" \
    --dry-run
  echo "Aplicando la sincronización de fuentes oficiales..."
  compose run --rm --volume "$APP_DIR/doc/data_font:/app/doc/data_font:ro" api \
    python manage.py sincronizar_fuentes_oficiales \
    "/app/doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx" \
    "/app/doc/data_font/Acuerdo de adopción Integral Municipal.pdf"
  if grep -q '^CATALOGO_DATOS_DEMO=' "$ENV_FILE"; then
    sed -i 's/^CATALOGO_DATOS_DEMO=.*/CATALOGO_DATOS_DEMO=0/' "$ENV_FILE"
  else
    printf '\nCATALOGO_DATOS_DEMO=0\n' >> "$ENV_FILE"
  fi
  chmod 600 "$ENV_FILE"
fi
compose up -d

echo "Despliegue completado. Commit: $RELEASE_COMMIT. Catálogo: https://$TARGET"
echo "Respaldo previo: $BACKUP_FILE"
echo "Para crear el primer usuario administrativo: cd \"$APP_DIR\" && sudo -n docker compose --env-file \"$ENV_FILE\" -f \"$COMPOSE_FILE\" exec api python manage.py createsuperuser"
