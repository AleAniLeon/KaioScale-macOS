#!/bin/bash
# KaioScale macOS OpenFOAM Setup Script (External GPLv3 CFD Solver)
# Supports:
#   --mode homebrew : Native macOS OpenFOAM via Homebrew (gerlero/openfoam — Apple Silicon & Intel)
#   --mode docker   : Official OpenFOAM v2412 container via Docker / Colima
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
export HOMEBREW_NO_ENV_HINTS=1
export HOMEBREW_NO_AUTO_UPDATE=1

mkdir -p "$(dirname "$LOG_FILE")"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=== KaioScale macOS OpenFOAM Setup (mode=$MODE) ==="

if [[ "$MODE" == "homebrew" ]]; then
    if ! command -v brew >/dev/null 2>&1; then
        if [[ -x /opt/homebrew/bin/brew ]]; then
            eval "$(/opt/homebrew/bin/brew shellenv)"
        elif [[ -x /usr/local/bin/brew ]]; then
            eval "$(/usr/local/bin/brew shellenv)"
        else
            echo "[ERRORE] Homebrew non trovato. Installalo da https://brew.sh e riprova."
            exit 1
        fi
    fi

    echo "[1/3] Aggiunta tap Homebrew gerlero/openfoam..."
    brew tap gerlero/openfoam

    echo "[2/3] Installazione OpenFOAM nativo macOS (gerlero/openfoam/openfoam)..."
    if brew list --cask gerlero/openfoam/openfoam >/dev/null 2>&1 || brew list --cask openfoam >/dev/null 2>&1; then
        echo "OpenFOAM risulta già installato via Homebrew: verifico aggiornamenti..."
        brew upgrade --cask gerlero/openfoam/openfoam || true
    elif brew list gerlero/openfoam/openfoam >/dev/null 2>&1 || brew list openfoam >/dev/null 2>&1; then
        echo "OpenFOAM formula già installata: verifico aggiornamenti..."
        brew upgrade gerlero/openfoam/openfoam || true
    else
        brew install gerlero/openfoam/openfoam
    fi

    # Rimuove eventuale attributo quarantena Gatekeeper su OpenFOAM.app
    for app_p in /Applications/OpenFOAM*.app; do
        if [[ -d "$app_p" ]]; then
            xattr -dr com.apple.quarantine "$app_p" 2>/dev/null || true
        fi
    done

    echo "[3/3] Verifica interFoam e mpirun..."
    FOUND_OK=0
    for w in openfoam openfoam2412 /opt/homebrew/bin/openfoam /usr/local/bin/openfoam /Applications/OpenFOAM*.app/Contents/Resources/etc/openfoam; do
        if command -v "$w" >/dev/null 2>&1 || [[ -x "$w" ]]; then
            if "$w" bash -c "command -v interFoam && command -v mpirun"; then
                FOUND_OK=1
                break
            elif "$w" -c "command -v interFoam && command -v mpirun"; then
                FOUND_OK=1
                break
            fi
        fi
    done
    if [[ "$FOUND_OK" -ne 1 ]]; then
        echo "[ERRORE] OpenFOAM installato ma comando interFoam non raggiungibile. Riavvia KaioScale e riprova 'Testa Ambiente'."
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
