#!/bin/bash
# KaioScale macOS OpenFOAM v2412 Setup Script (External GPLv3 CFD Solver)
# Supports:
#   --mode homebrew | native : Official native macOS OpenFOAM-v2412.app (gerlero/openfoam-app,
#                              Apple Silicon arm64 & Intel x86_64, SHA-256 verified, zero Homebrew required)
#   --mode docker            : Official OpenFOAM v2412 container via Docker / Colima
set -euo pipefail

MODE="homebrew"
LOG_FILE="$HOME/Library/Application Support/KaioScale/logs/openfoam_macos_setup.log"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --mode) MODE="${2:-homebrew}"; shift 2 ;;
        --log) LOG_FILE="${2:-$LOG_FILE}"; shift 2 ;;
        *) shift ;;
    esac
done

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
export NONINTERACTIVE=1
export HOMEBREW_NO_ENV_HINTS=1
export HOMEBREW_NO_AUTO_UPDATE=1

mkdir -p "$(dirname "$LOG_FILE")"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=== KaioScale macOS OpenFOAM v2412 Setup (mode=$MODE) ==="

_verify_openfoam_wrapper() {
    local w="$1"
    if [[ ! -x "$w" ]] && ! command -v "$w" >/dev/null 2>&1; then
        return 1
    fi
    if "$w" bash -c "command -v interFoam && command -v mpirun" 2>/dev/null; then
        return 0
    fi
    if "$w" -c "command -v interFoam && command -v mpirun" 2>/dev/null; then
        return 0
    fi
    return 1
}

if [[ "$MODE" == "homebrew" || "$MODE" == "native" ]]; then
    # 0. Check if a working OpenFOAM.app or CLI wrapper is already installed
    for existing in \
        "/Applications/OpenFOAM-v2412.app/Contents/Resources/etc/openfoam" \
        "$HOME/Applications/OpenFOAM-v2412.app/Contents/Resources/etc/openfoam" \
        /Applications/OpenFOAM*.app/Contents/Resources/etc/openfoam \
        "$HOME"/Applications/OpenFOAM*.app/Contents/Resources/etc/openfoam \
        /opt/homebrew/bin/openfoam2412 \
        /opt/homebrew/bin/openfoam \
        /usr/local/bin/openfoam2412 \
        /usr/local/bin/openfoam; do
        if [[ -x "$existing" ]]; then
            echo "[INFO] Trovato OpenFOAM esistente: $existing — verifica in corso..."
            if _verify_openfoam_wrapper "$existing"; then
                echo "=== OPENFOAM MACOS GIA PRONTO ($existing) ==="
                exit 0
            fi
        fi
    done

    ARCH="$(uname -m)"
    if [[ "$ARCH" == "arm64" ]]; then
        OF_URL="https://github.com/gerlero/openfoam-app/releases/download/v2.1.2/openfoam2412-app-arm64.zip"
        OF_SHA256="0611ebfaf09c2585fd58d6363b986b9d762f7ebd6cd544b36eadb6ffd8b5683d"
        echo "[INFO] Architettura rilevata: Apple Silicon (arm64)"
    else
        OF_URL="https://github.com/gerlero/openfoam-app/releases/download/v2.1.2/openfoam2412-app-x86_64.zip"
        OF_SHA256="4059d8d2cf3620947a4c10838a9f79958185483ac1a54fe4f0b336457961abc5"
        echo "[INFO] Architettura rilevata: Intel (x86_64)"
    fi

    WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/kaioscale_of_setup.XXXXXX")"
    trap 'rm -rf "$WORK_DIR"' EXIT
    ZIP_PATH="$WORK_DIR/openfoam2412-app.zip"

    echo "[1/4] Download pacchetto ufficiale OpenFOAM v2412 per macOS (gerlero/openfoam-app)..."
    curl -fL --retry 3 --retry-delay 2 --progress-bar -o "$ZIP_PATH" "$OF_URL"

    echo "[2/4] Verifica integrità crittografica SHA-256..."
    ACTUAL_SHA="$(shasum -a 256 "$ZIP_PATH" | awk '{print $1}')"
    if [[ "$ACTUAL_SHA" != "$OF_SHA256" ]]; then
        echo "[ERRORE] Checksum SHA-256 non corrispondente! Atteso: $OF_SHA256, ottenuto: $ACTUAL_SHA"
        exit 1
    fi
    echo "[OK] SHA-256 verificato: $ACTUAL_SHA"

    echo "[3/4] Estrazione e installazione OpenFOAM-v2412.app..."
    ditto -xk "$ZIP_PATH" "$WORK_DIR/extract"
    SRC_APP="$WORK_DIR/extract/OpenFOAM-v2412.app"
    if [[ ! -d "$SRC_APP" ]]; then
        SRC_APP="$(find "$WORK_DIR/extract" -maxdepth 2 -name 'OpenFOAM*.app' -type d | head -n 1 || true)"
    fi
    if [[ -z "$SRC_APP" || ! -d "$SRC_APP" ]]; then
        echo "[ERRORE] Bundle OpenFOAM-v2412.app non trovato nell'archivio scaricato."
        exit 1
    fi

    APP_BASENAME="$(basename "$SRC_APP")"
    if [[ -w "/Applications" ]]; then
        TARGET_DIR="/Applications"
    else
        TARGET_DIR="$HOME/Applications"
        mkdir -p "$TARGET_DIR"
    fi
    DEST_APP="$TARGET_DIR/$APP_BASENAME"
    if [[ -d "$DEST_APP" ]]; then
        if [[ -x "$DEST_APP/Contents/Resources/volume" ]]; then
            "$DEST_APP/Contents/Resources/volume" eject >/dev/null 2>&1 || true
        fi
        rm -rf "$DEST_APP"
    fi
    mv "$SRC_APP" "$DEST_APP"
    xattr -dr com.apple.quarantine "$DEST_APP" 2>/dev/null || true
    echo "[OK] Installato in: $DEST_APP"

    WRAPPER="$DEST_APP/Contents/Resources/etc/openfoam"
    # Crea symlink CLI di comodo se una directory bin utente/Homebrew è scrivibile
    for bin_dir in /opt/homebrew/bin /usr/local/bin; do
        if [[ -d "$bin_dir" && -w "$bin_dir" ]]; then
            ln -sf "$WRAPPER" "$bin_dir/openfoam2412" 2>/dev/null || true
            if [[ ! -e "$bin_dir/openfoam" ]]; then
                ln -sf "$WRAPPER" "$bin_dir/openfoam" 2>/dev/null || true
            fi
            break
        fi
    done

    echo "[4/4] Montaggio volume APFS case-sensitive e verifica interFoam + mpirun..."
    if [[ -x "$DEST_APP/Contents/Resources/volume" ]]; then
        "$DEST_APP/Contents/Resources/volume" -quiet mount || true
    fi
    if ! _verify_openfoam_wrapper "$WRAPPER"; then
        echo "[ERRORE] OpenFOAM installato in $DEST_APP ma interFoam/mpirun non rispondono."
        exit 1
    fi
    echo "=== SETUP OPENFOAM MACOS COMPLETATO ==="

elif [[ "$MODE" == "docker" ]]; then
    if ! command -v docker >/dev/null 2>&1; then
        echo "[ERRORE] Docker/Colima non trovato. Installa Docker Desktop oppure 'brew install colima docker' e avvialo."
        exit 1
    fi
    echo "[1/2] Scaricamento immagine OpenFOAM v2412 (microfluidica/openfoam:2412)..."
    docker pull microfluidica/openfoam:2412
    echo "[2/2] Verifica container..."
    docker run --rm microfluidica/openfoam:2412 bash -lc "command -v interFoam && command -v mpirun"
    echo "=== SETUP DOCKER OPENFOAM COMPLETATO ==="
else
    echo "[ERRORE] Modalita sconosciuta: $MODE"
    exit 2
fi
