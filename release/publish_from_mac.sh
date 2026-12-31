#!/bin/bash
# One-command local macOS Apple Silicon build, verification & signed OTA live publish helper.
# Usage: bash release/publish_from_mac.sh [version] [--no-publish]
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

VER="${1:-$(python3 -c 'import re; txt=open("src/core/version.py").read(); print(re.search(r"APP_VERSION\s*=\s*\"([^\"]+)\"", txt).group(1))' 2>/dev/null || echo '3.0.0-beta.1')}"
PUB_FLAG="--publish"
if [[ "${2:-}" == "--no-publish" ]]; then
  PUB_FLAG=""
fi

echo "=== KaioScale macOS Local Build & Release (v${VER}) ==="

# Ensure Python 3.11 venv via uv or python3.11
if [ ! -x ".venv/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.11 .venv
  elif command -v python3.11 >/dev/null 2>&1; then
    python3.11 -m venv .venv
  else
    echo "[INFO] Installazione uv per Python 3.11..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
    uv venv --python 3.11 .venv
  fi
fi

# shellcheck disable=SC1091
source .venv/bin/activate
if command -v uv >/dev/null 2>&1; then
  uv pip install -r requirements.txt pyinstaller ruff
else
  pip install -r requirements.txt pyinstaller ruff
fi

echo "[1/5] Lint & Test suite (pytest)..."
ruff check src tests
QT_QPA_PLATFORM=offscreen pytest tests/ -v

echo "[2/5] Verifica OpenFOAM v2412 reale (--self-check)..."
python -m src.main --self-check

echo "[3/5] Compilazione nativa KaioScale.app + --smoke-test compilato..."
python build/build_macos.py --dist-dir dist_macos

echo "[4/5] Packaging DMG + Patch ZIP + firma Ed25519..."
if [ -n "$PUB_FLAG" ] && [ -z "${OTA_ED25519_PRIVATE_KEY_B64:-}" ] && [ ! -f "$HOME/.kaioscale_signing/ota_ed25519_private.pem" ]; then
  echo "[ERRORE] Chiave privata Ed25519 mancante: copia ota_ed25519_private.pem in ~/.kaioscale_signing/ oppure imposta OTA_ED25519_PRIVATE_KEY_B64." >&2
  exit 2
fi

python release/release_ota_macos.py \
  --version "$VER" \
  --repo "AleAniLeon/KaioScale-macOS" \
  --app dist_macos/KaioScale.app \
  --notes "KAIOSCALE V3 BETA (v${VER}) per macOS — Fix definitivo errore CFD 132 su Apple Silicon, nuova sezione autonoma Telemetrie (AiM MyChron 5/5S/6) e OTA firmato Ed25519." \
  $PUB_FLAG

echo "[5/5] COMPLETATO! Artefatti in Output/ota_macos_v${VER}/"
