#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${API_BASE_URL:-}" ]]; then
  echo "ERROR: Define API_BASE_URL en Vercel con la URL pública del backend, por ejemplo https://api.midominio.com/api/v1" >&2
  exit 1
fi

API_BASE_URL="${API_BASE_URL%/}"

if [[ "$API_BASE_URL" != https://* ]]; then
  echo "ERROR: API_BASE_URL debe usar https://; el sitio de Vercel se sirve por HTTPS y el navegador bloquea llamadas HTTP." >&2
  exit 1
fi

case "$API_BASE_URL" in
  https://localhost|https://localhost:*|https://127.*|https://10.*)
    echo "ERROR: API_BASE_URL no puede apuntar a localhost ni a una IP privada en un build de Vercel." >&2
    exit 1
    ;;
esac

if [[ "$API_BASE_URL" != */api/v1 ]]; then
  echo "ERROR: API_BASE_URL debe incluir el prefijo del API, por ejemplo https://api.midominio.com/api/v1" >&2
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FLUTTER_VERSION="${FLUTTER_VERSION:-3.50.1}"
FLUTTER_HOME="${FLUTTER_HOME:-$HOME/flutter-$FLUTTER_VERSION}"

if [[ -z "$FLUTTER_HOME" || "$FLUTTER_HOME" == "/" ]]; then
  echo "ERROR: FLUTTER_HOME no es una ruta válida." >&2
  exit 1
fi

if [[ ! -x "$FLUTTER_HOME/bin/flutter" ]]; then
  echo "Instalando Flutter ${FLUTTER_VERSION} en ${FLUTTER_HOME}..."
  rm -rf "$FLUTTER_HOME"
  mkdir -p "$(dirname "$FLUTTER_HOME")"
  git clone --depth 1 --branch "$FLUTTER_VERSION" https://github.com/flutter/flutter.git "$FLUTTER_HOME"
  git config --global --add safe.directory "$FLUTTER_HOME" 2>/dev/null || true
fi

export PATH="$FLUTTER_HOME/bin:$PATH"
export FLUTTER_SUPPRESS_ANALYTICS=true
export CI=true

flutter --version
flutter config --enable-web
cd "$ROOT_DIR/mobile"
flutter pub get
flutter build web \
  --release \
  --no-pub \
  --no-wasm-dry-run \
  --web-content-hash \
  --dart-define=API_BASE_URL="$API_BASE_URL"
