#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOY_HOST="${DEPLOY_HOST:-}"
DEPLOY_USER="${DEPLOY_USER:-ubuntu}"
DOMAIN="${DOMAIN:-}"
PUBLIC_IP="${PUBLIC_IP:-}"
SSH_KEY_PATH="${SSH_KEY_PATH:-}"
SYNC_OFFICIAL_DATA="${SYNC_OFFICIAL_DATA:-0}"
REMOTE_DIR="tramites-y-servicios"

for command in ssh tar curl getent awk sort grep git; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "ERROR: falta el comando requerido: $command" >&2
    exit 1
  fi
done

if [[ ! "$DEPLOY_USER" =~ ^[a-z_][a-z0-9_-]*[$]?$ ]]; then
  echo "ERROR: DEPLOY_USER no es válido." >&2
  exit 2
fi
if [[ ! "$DEPLOY_HOST" =~ ^[a-zA-Z0-9]([a-zA-Z0-9.-]{0,251}[a-zA-Z0-9])?$ ]]; then
  echo "ERROR: define DEPLOY_HOST como una dirección IPv4 o DNS válida." >&2
  exit 2
fi
if [[ -n "$DOMAIN" && -n "$PUBLIC_IP" ]] || [[ -z "$DOMAIN" && -z "$PUBLIC_IP" ]]; then
  echo "ERROR: define exactamente uno de DOMAIN o PUBLIC_IP." >&2
  exit 2
fi
if [[ -n "$PUBLIC_IP" ]]; then
  if [[ ! "$PUBLIC_IP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
    echo "ERROR: PUBLIC_IP debe ser una dirección IPv4." >&2
    exit 2
  fi
  DEPLOYMENT_MODE="ip"
  DEPLOYMENT_TARGET="$PUBLIC_IP"
  SITE_URL="https://$PUBLIC_IP"
else
  if [[ ! "$DOMAIN" =~ ^([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$ ]]; then
    echo "ERROR: define DOMAIN como un dominio DNS completo apuntando a la instancia EC2." >&2
    exit 2
  fi
  if [[ "$DOMAIN" =~ \.(example|test|invalid|localhost)$ ]]; then
    echo "ERROR: DOMAIN debe ser un dominio público bajo tu control." >&2
    exit 2
  fi
  DEPLOYMENT_MODE="domain"
  DEPLOYMENT_TARGET="$DOMAIN"
  SITE_URL="https://$DOMAIN"
fi
if [[ ! "$SYNC_OFFICIAL_DATA" =~ ^[01]$ ]]; then
  echo "ERROR: SYNC_OFFICIAL_DATA debe ser 0 o 1." >&2
  exit 2
fi
if [[ -z "$SSH_KEY_PATH" || ! -f "$SSH_KEY_PATH" ]]; then
  echo "ERROR: define SSH_KEY_PATH con la ruta de una clave SSH privada existente." >&2
  exit 2
fi

RELEASE_COMMIT="$(git rev-parse --verify HEAD)"
if [[ -n "$(git status --porcelain --untracked-files=all -- server client deploy README.md .dockerignore)" ]]; then
  echo "ERROR: hay cambios locales en los archivos de despliegue. Publica el commit antes de desplegar." >&2
  exit 2
fi

HOST_IPS="$(getent ahostsv4 "$DEPLOY_HOST" | awk '{print $1}' | sort -u || true)"
if [[ -n "$PUBLIC_IP" ]]; then
  if [[ -z "$HOST_IPS" ]] || ! grep -Fx "$PUBLIC_IP" <<<"$HOST_IPS" >/dev/null; then
    echo "ERROR: PUBLIC_IP debe coincidir con una IPv4 resuelta por DEPLOY_HOST." >&2
    exit 2
  fi
else
  DOMAIN_IPS="$(getent ahostsv4 "$DOMAIN" | awk '{print $1}' | sort -u || true)"
  if [[ -z "$HOST_IPS" || -z "$DOMAIN_IPS" ]] ||
    ! grep -Fxf <(printf '%s\n' "$HOST_IPS") <(printf '%s\n' "$DOMAIN_IPS") >/dev/null; then
    echo "ERROR: DOMAIN debe resolver a la misma instancia IPv4 que DEPLOY_HOST." >&2
    exit 2
  fi
fi
if [[ "$SYNC_OFFICIAL_DATA" == "1" ]] &&
  { [[ ! -f "doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx" ]] ||
    [[ ! -f "doc/data_font/Acuerdo de adopción Integral Municipal.pdf" ]]; }; then
  echo "ERROR: faltan el XLS o el PDF municipal para sincronizar los datos oficiales." >&2
  exit 2
fi
if [[ "$SYNC_OFFICIAL_DATA" == "1" ]]; then
  for source in \
    "doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx" \
    "doc/data_font/Acuerdo de adopción Integral Municipal.pdf"; do
    if ! git cat-file -e "$RELEASE_COMMIT:$source" 2>/dev/null ||
      ! git diff --quiet "$RELEASE_COMMIT" -- "$source"; then
      echo "ERROR: la fuente $source debe formar parte del commit limpio que se va a desplegar." >&2
      exit 2
    fi
  done
fi

TARGET="$DEPLOY_USER@$DEPLOY_HOST"
SSH_OPTIONS=(
  -i "$SSH_KEY_PATH"
  -o BatchMode=yes
  -o IdentitiesOnly=yes
  -o StrictHostKeyChecking=yes
  -o ConnectTimeout=15
)

echo "Verificando SSH autenticado y host conocido..."
ssh "${SSH_OPTIONS[@]}" "$TARGET" true
ssh "${SSH_OPTIONS[@]}" "$TARGET" "mkdir -p \"\$HOME/$REMOTE_DIR\""

echo "Transfiriendo el código fuente sin claves, entornos locales ni bases de desarrollo..."
TRANSFER_PATHS=(server client deploy README.md .dockerignore)
if [[ "$SYNC_OFFICIAL_DATA" == "1" ]]; then
  TRANSFER_PATHS+=(
    "doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx"
    "doc/data_font/Acuerdo de adopción Integral Municipal.pdf"
  )
fi
tar -czf - \
  --exclude=.git \
  --exclude='*.pem' \
  --exclude='*.key' \
  --exclude='*.ppk' \
  --exclude=id_rsa \
  --exclude=id_ed25519 \
  --exclude='.env' \
  --exclude='.env.*' \
  --exclude='*/.env' \
  --exclude='*/.env.*' \
  --exclude=server/.venv \
  --exclude=server/db.sqlite3 \
  --exclude=server/staticfiles \
  --exclude=server/media \
  --exclude=client/node_modules \
  --exclude=client/.next \
  --exclude=deploy/.env.production \
  --exclude=deploy/backups \
  --exclude=deploy/credenciales-demo.txt \
  "${TRANSFER_PATHS[@]}" |
  ssh "${SSH_OPTIONS[@]}" "$TARGET" "tar -xzf - -C \"\$HOME/$REMOTE_DIR\""

echo "Desplegando el commit $RELEASE_COMMIT: construyendo contenedores y respaldando la base de datos..."
ssh "${SSH_OPTIONS[@]}" "$TARGET" \
  "bash \"\$HOME/$REMOTE_DIR/deploy/remote-deploy.sh\" '$DEPLOYMENT_TARGET' '$DEPLOYMENT_MODE' '$SYNC_OFFICIAL_DATA' '$RELEASE_COMMIT'"

echo "Comprobando HTTPS y el endpoint de salud..."
curl --fail --silent --show-error --retry 30 --retry-connrefused --retry-delay 10 --max-time 15 \
  "$SITE_URL/api/health/" >/dev/null
curl --fail --silent --show-error --retry 10 --retry-connrefused --retry-delay 5 --max-time 15 \
  "$SITE_URL/" >/dev/null

echo "Verificación completada: $SITE_URL"
