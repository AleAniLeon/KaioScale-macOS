#!/bin/bash
# KaioScale macOS OpenFOAM v2412 Setup Script (External GPLv3 CFD Solver)
# Supports:
#   --mode homebrew : Native macOS OpenFOAM v2412 via Homebrew (Apple Silicon & Intel)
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

mkdir -p "$(dirname "$LOG_FILE")"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=== KaioScale macOS OpenFOAM v2412 Setup (mode=$MODE) ==="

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
    echo "[1/2] Installazione OpenFOAM v2412 nativo macOS (gerlero/openfoam)..."
    brew install --no-quarantine gerlero/openfoam/openfoam || brew upgrade gerlero/openfoam/openfoam
    echo "[2/2] Verifica interFoam e mpirun..."
    if command -v openfoam2412 >/dev/null 2>&1; then
        openfoam2412 -c "command -v interFoam && command -v mpirun"
    elif command -v openfoam >/dev/null 2>&1; then
        openfoam -c "command -v interFoam && command -v mpirun"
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
