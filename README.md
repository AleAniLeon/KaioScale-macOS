# KaioScale per macOS

**KaioScale** è un'app desktop open-source (MIT) per **macOS 12+ (Apple Silicon & Intel)** dedicata alla metrologia CAD 3D, alla simulazione CFD multifase automatizzata (**OpenFOAM v2412**) e alla simulazione giro/partenza/telemetria per **eliche di superficie 3 pale sinistrorse (LH)** della categoria motonautica **UIM Formula 125 Hydro GP**.

## Funzionalità Principali (KAIOSCALE V3 BETA — v3.0.0-beta.1)
- **Sezione autonoma `Telemetrie` (AiM MyChron 5 / 5S / 6):** importazione nativa `.xrk`/`.xrz`, `.csv` (AiM RS2/RS3 e generici), `.gpx` e `.ks_tel` con Drag & Drop e copia immutabile dei file originali, archivio persistente SQLite + NPZ con cartelle/filtri/rinomina/export, confronto multi-giro allineato via GPS con Delta-Time (`Δt`) e settori S1/S2/S3, grafici `pyqtgraph` sincronizzati a 60 fps, mappa circuito GPS interattiva e rilevamento Wi-Fi / Race Studio 3 / USB-C.
- **Motore CFD OpenFOAM v2412 resiliente su Apple Silicon:** fix definitivo dell'errore `132` (`SIGILL`) con sanitizzazione ambiente PyInstaller/Qt, `FOAM_SIGFPE=false`, `TMPDIR` corto isolato per PMIx/OpenMPI 5+, checkpoint verificati (`.kaioscale_state.json`), retry progressivo con escalation MPI (`default` → `tcp_safe` → seriale), watchdog di timeout e gate rigoroso di integrità post-run.
- **Viewer 3D OpenGL Offscreen-FBO 4× MSAA** con rilevamento topologico a componenti connesse delle 3 pale, piano d'acqua regolabile, orbita/pan/zoom con inerzia e doppio clic per centrare.
- **Metrologia automatica 0.30R–0.90R** (diametro, EAR, passo corda/ingresso/cup, rake, spessore TE, chiusura automatica del foro mozzo per CFD).
- **Simulazione Rapida + Completa OpenFOAM v2412** (nativo macOS via Homebrew oppure container Docker/Colima) con pre-flight automatico, residui live, pausa/ripresa (`writeNow`/`latestTime`), annullamento pulito e protezione chiusura finestra.
- **Interfaccia Liquid Glass nativa macOS** con `NSVisualEffectView`, 3 temi (*Pietra & Salvia*, *Oceano*, *Grafite*), modalità *Chiaro / Scuro / Automatico (macOS)*, modalità guidata *Easy | Pro*, slider live *Trasparenza / Sfocatura desktop / Tinta / Effetti* e anelli telemetrici animati.
- **Confronto A/B affiancato (4+ eliche)** con fascia orizzontale scorrevole, grafico *Vmax* sempre visibile, curve sovrapposte ed export completo **PDF A4 / CSV / JSON / STL**.
- **Aggiornamenti OTA firmati Ed25519 + SHA-256** con sostituzione atomica di `KaioScale.app` e riavvio automatico.

## Installazione
1. Scarica `KaioScale_macOS.dmg` dall'[ultima Release](https://github.com/AleAniLeon/KaioScale-macOS/releases/latest).
2. Trascina **KaioScale.app** nella cartella **Applicazioni**.
3. Al primo avvio (app open-source senza certificato notarizzato Apple Developer): fai clic destro su `KaioScale.app` → **Apri**, oppure esegui in Terminale:
   ```bash
   xattr -dr com.apple.quarantine /Applications/KaioScale.app
   ```

## Configurazione OpenFOAM v2412 su macOS (opzionale, solo per Simulazione Completa)
Dall'app clicca **Ambiente CFD** nella barra in alto oppure esegui:
```bash
bash installer/setup_openfoam_macos.sh --mode homebrew
```
(In alternativa `--mode docker` con Docker Desktop / Colima).

## Sviluppo & Test da Sorgente
```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt ruff
ruff check src tests
pytest tests/ -v
python -m src.main
```

## Licenza
Codice sorgente KaioScale rilasciato sotto licenza **MIT**. OpenFOAM v2412 è un solver esterno con licenza **GPLv3** scaricato separatamente.
