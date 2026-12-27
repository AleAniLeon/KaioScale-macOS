# Changelog — KaioScale per macOS

Tutte le modifiche rilevanti a **KaioScale per macOS** sono documentate in questo file.

## [1.0.0] — Prima Release Ufficiale macOS (Apple Silicon)

### Aggiunto
- **Porting nativo completo per macOS 12+ (Apple Silicon & Intel)** con parità funzionale e numerica esatta rispetto alla fisica UIM Formula 125 Hydro GP.
- **Vibrancy & trasparenza nativa macOS:** integrazione `NSWindow` / `NSVisualEffectView` (sfocatura desktop live, polarità Chiara/Scura automatica di sistema, fallback automatico su *Riduci trasparenza* / *Aumenta contrasto*), resize nativo sui bordi (`startSystemResize`) e drag finestra (`startSystemMove`).
- **Viewer 3D GPU OpenGL (`OpenGL.framework` FBO 4× MSAA)** con segmentazione topologica a componenti connesse delle 3 pale e fallback software automatico.
- **Isolamento completo dati utente macOS:** log, cache, preset, export e casi CFD salvati in `~/Library/Application Support/KaioScale` (zero scritture dentro `KaioScale.app`).
- **Backend CFD OpenFOAM v2412 per macOS:** rilevamento automatico di OpenFOAM nativo macOS (Homebrew `gerlero/openfoam`) e container Docker/Colima (`microfluidica/openfoam:2412`), script guidato `setup_openfoam_macos.sh`, pre-flight animato, pausa/ripresa, annullamento e arresto pulito dell'intero gruppo di processi (`killpg`) alla chiusura dell'app.
- **UI completa:** 3 temi (*Pietra & Salvia*, *Oceano*, *Grafite*), modalità *Easy | Pro*, anelli animati `OutExpo` su Risultati e Confronto, fascia orizzontale scorrevole per 4+ eliche con card *Vmax* sempre visibile ed export PDF/CSV/JSON/STL.
- **Auto-updater OTA firmato Ed25519 + SHA-256 per macOS:** download verificato, sostituzione atomica di `KaioScale.app` tramite `ditto`/`hdiutil`, rimozione `com.apple.quarantine` e riavvio automatico tramite `open -n`.
- **Pipeline CI/CD reale su Apple Silicon (`macos-14`):** `ruff`, suite completa `pytest`, compilazione bundle `.app`, `--smoke-test` compilato, creazione `KaioScale_macOS.dmg` + `KaioScale_macOS_Patch_v1.0.0.zip` e firma Ed25519 `latest.json`.
