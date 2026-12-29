# Changelog — KaioScale per macOS

Tutte le modifiche rilevanti a **KaioScale per macOS** sono documentate in questo file.

## [1.0.4] — Fix Setup OpenFOAM macOS, Slider Estetici & Ottimizzazione Apple Silicon

### Corretto
- **Fix definitivo installazione e rilevamento OpenFOAM v2412 su macOS:** `setup_openfoam_macos.sh` ora scarica e installa direttamente il bundle ufficiale nativo `OpenFOAM-v2412.app` (Apple Silicon `arm64` e Intel `x86_64`) con verifica crittografica SHA-256, estrazione `ditto`, rimozione quarantena Gatekeeper, montaggio automatico del volume APFS case-sensitive e verifica `interFoam`/`mpirun` senza alcuna dipendenza da Homebrew o versioni macOS specifiche. Esteso il rilevamento anche a `~/Applications/OpenFOAM*.app` con timeout dedicato al primo montaggio APFS e rilevamento dinamico dei flag `mpirun`.
- **Fix slider estetici Liquid Glass (`Trasparenza`, `Sfocatura desktop`, `Tinta`, `Intensità effetti`):** implementato il mapping diretto 1:1 del puntatore su `GlassSlider` (eliminando gli scatti/offset del `QStyle` nativo macOS), rimossi i salti bruschi di materiale e la sparizione improvvisa della sfocatura a 100% trasparenza in `NSVisualEffectView`, aggiunto debouncing dei salvataggi su disco durante il trascinamento e clamping del popover dentro i bordi dello schermo MacBook.

### Migliorato
- **Ottimizzazione nativa Apple Silicon (M1 / M2 / M3 / M4):** rilevamento dei Performance Core dedicati (`hw.perflevel0.physicalcpu`) per eseguire i rank MPI OpenFOAM esclusivamente sui P-core (lasciando gli E-core liberi per macOS/UI ed evitando rallentamenti di barriera `MPI_Allreduce`), blocco dei thread OpenMP/Accelerate annidati (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `VECLIB_MAXIMUM_THREADS=1`), lettura istantanea delle preferenze macOS tramite `plistlib` (zero subprocess `defaults read` sul thread UI), rimozione del timer GDI Win32 su macOS e pausa automatica delle animazioni ambientali quando la finestra è in background o ridotta a icona per ridurre i consumi a batteria.

## [1.0.3] — Fix Crash OpenFOAM sul Punto E (Partenza con Lift -4.5 cm)

### Corretto
- **Fix definitivo del crash sul Punto E (`E_lift45` / partenza con lift giù -4.5 cm):** proporzionata dinamicamente la suddivisione verticale `blockMesh` (`ny_bot`/`ny_top`) e il grading (`0.50`/`2.00`) attorno a `waterline_y_m` per mantenere celle uniformi attraverso `amiCylinder` (eliminando le facce `cyclicAMI` a peso nullo/eccessivo `min=0, max=3.5`), e passato `GAMG` a `smoother GaussSeidel` con `cacheAgglomeration false` per stabilità incondizionata su mesh rotanti `cyclicAMI`.

## [1.0.2] — Fix Setup OpenFOAM Homebrew, Fix Certificati SSL OTA & Ottimizzazioni Native macOS

### Corretto
- **Fix installazione OpenFOAM nativo macOS (Homebrew):** rimossa l'opzione obsoleta `--no-quarantine` da `setup_openfoam_macos.sh`, aggiunto `brew tap gerlero/openfoam` esplicito, rimozione automatica della quarantena su `/Applications/OpenFOAM*.app`, supporto completo alla sintassi reale `openfoam bash -c` / `openfoam bash <script>` e rilevamento automatico di `/Applications/OpenFOAM*.app` anche quando KaioScale viene avviato dal Finder/Dock.
- **Fix errore `SSL: CERTIFICATE_VERIFY_FAILED` negli aggiornamenti OTA macOS:** incluso il bundle di certificati root `certifi` dentro `KaioScale.app` (`--collect-data certifi`), configurazione automatica `SSL_CERT_FILE` all'avvio e contesto TLS esplicito su tutte le richieste HTTPS di controllo/download OTA.
- **Riavvio automatico OTA macOS irrobustito:** aggiunta pulizia quarantena + aggiornamento timestamp bundle (`touch`) per LaunchServices + fallback diretto su `Contents/MacOS/KaioScale` qualora `open -n` fallisca, così l'app si aggiorna e si riapre da sola come su Windows.

### Migliorato
- **Vibrancy nativa macOS (`NSVisualEffectView`) immediata con angoli arrotondati:** inizializzazione del frame su `initWithFrame:` e clipping del layer arrotondato all'apertura della finestra senza attendere il primo ridimensionamento.
- **Prevenzione App Nap / sospensione durante CFD:** esecuzione OpenFOAM su macOS protetta con `caffeinate -i` per evitare rallentamenti o stop su MacBook durante simulazioni lunghe, più bootstrap automatico di `/opt/homebrew/bin` e `/usr/local/bin` nel `PATH`.

## [1.0.1] — Ottimizzazione Velocità CFD OpenFOAM (~10× più veloce) & Controlli Rapidi

### Migliorato
- **Accelerazione Simulazione Completa OpenFOAM (~10×):** sostituito il solver di pressione `PCG/DIC` con `GAMG` (`DICGaussSeidel`, `cacheAgglomeration true`, `maxIter 60`), ottimizzati i sub-cicli MULES (`nAlphaSubCycles 2`, `nAlphaCorr 1`, `alphaApplyPrevCorr yes`) e `PIMPLE` (`nOuterCorrectors 1`), eliminando divergenze su `cyclicAMI` e crolli di `deltaT`.
- **Auto-rilevamento core fisici reali (`hw.physicalcpu`):** imposta automaticamente il numero ottimale di rank MPI per massimizzare le prestazioni su Apple Silicon e Intel macOS.
- **Controlli rapidi nella scheda Simulazione:** aggiunti selettore qualità/velocità mesh (`Veloce ~120k`, `Standard ~205k`, `Alta Def. ~420k`) e selettore core MPI sincronizzati con la scheda Parametri, aggiornamento badge per `point_id` e stima ETA adattiva.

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
