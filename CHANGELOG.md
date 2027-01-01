# Changelog — KaioScale per macOS

Tutte le modifiche rilevanti a **KaioScale per macOS** sono documentate in questo file.

## [4.0.0-beta.4] — KAIOSCALE V4 BETA — AI POWERED: Barra Delta ad Alto Contrasto, Pannelli 100% Modulabili & Ottimizzazione 60–120 FPS Apple Silicon

### Corretto & Migliorato
- **Barra Delta (`Δ TEMPO` e `Δ METRI`) sempre visibile e ad alto contrasto:** ripristinata in primo piano con due pillole dedicate con bordo e tinta dinamica verde/rosso (più veloce / più lento, avanti / indietro in metri) sempre leggibili anche in tema Scuro e sia in modalità Distanza sia in modalità Tempo, mantenendo il grafico dedicato `Delta Tempo (Δt)` in cima allo stack.
- **Pannelli Telemetrie 100% modulabili e ridimensionabili:** rimossi i limiti di larghezza rigidi sugli splitter laterali, aggiunti splitter verticali modulabili sia a sinistra (Giri / Canali) sia a destra (Valori Live / Analisi & Settori / Circuito GPS), aggiunti pulsanti rapidi indipendenti **`Canali`** e **`Live & GPS`** nella barra superiore e salvataggio automatico delle proporzioni scelte tra un avvio e l'altro.
- **Ottimizzazione profonda fluidità UI su macOS Apple Silicon Retina (60–120 fps):**
  - Motore grafico **Liquid Glass** ottimizzato per Retina 2×: rimossa la riallocazione continua 2880×1800 del backdrop (cache compatta scalata al volo + pausa drift durante interazione + card sempre disegnate dalla cache statica `_shell_pm` senza ricalcoli completi sul movimento mouse).
  - **Grafici telemetrie e Mappa GPS ultra-fluidi:** superficie plot ottimizzata con `SmartViewportUpdate` + `CacheBackground`, coalescing frame degli eventi trackpad (zero coda lag a 120–240 Hz), campionamento cursore **O(1)** senza allocazioni NumPy, cache brush/pen della mappa GPS e zero `setStyleSheet`/`setText` ridondanti.
  - **Navigazione tra schede istantanea:** eliminati i blocchi offscreen `QGraphicsOpacityEffect` sulle pagine con grafici e 3D.

## [4.0.0-beta.3] — KAIOSCALE V4 BETA — AI POWERED: Barra Delta Superiore Reale (Δ Tempo & Δ Metri) & Massima Area Grafici

### Corretto & Migliorato
- **Fix Delta reale (`Δ TEMPO` e `Δ METRI`) spostato nella barra superiore:** rimossa la confusione con il tempo trascorso dall'inizio del giro; ora la barra superiore mostra in grande e a colpo d'occhio i veri delta giro-vs-giro (`Δt` in secondi e `Δm` in metri proiettati sul tracciato GPS con coerenza di segno 1:1 sia in modalità **Distanza** sia in modalità **Tempo**), con la posizione del cursore separata sulla destra.
- **Rimossa la barra Zoom+/−/Adatta/Auto-Y:** tutte le operazioni di zoom e scorrimento avvengono via gesture (trascina = zoom, 2 dita trackpad = scorri, doppio clic = 100%, Auto-Y sempre attivo), recuperando spazio verticale per i grafici.
- **Grafici protagonisti al centro:** ristretti ulteriormente la colonna canali a sinistra (`154–186 px`) e la colonna valori live + mappa GPS a destra (`196–234 px`) per lasciare massima larghezza e altezza ai grafici telemetrici.

## [4.0.0-beta.2] — KAIOSCALE V4 BETA — AI POWERED: Dashboard Live Delta Tempo/Metri, Slide Trackpad 2 Dita & RoxAI 2T High-Performance

### Migliorato
- **Nuova Dashboard Live al Cursore & Layout Analisi Telemetrie:**
  - **Analisi Automatica & Settori** messa in secondo piano (nascosta di default) con pulsante dedicato **`Analisi & Settori`** nella barra superiore per aprirla solo quando serve.
  - **Valori Live dei canali selezionati** spostati in alto a destra (al posto della mappa) in formato ampio e leggibile a colpo d'occhio, con aggiornamento a 60 fps senza scritte piccole sopra i grafici.
  - **Doppio Delta `TEMPO (Δt)` + `METRI (Δm)` sempre calcolato e ben visibile** nella dashboard live sia in modalità grafico **Distanza** sia in modalità **Tempo**.
  - **Mappa Circuito GPS** spostata in basso a destra sotto i valori live.
  - **Barra laterale canali ultra-compatta:** ristretta al minimo per leggere chiaramente i nomi dei canali rimuovendo le unità di misura ridondanti, dando ancora più larghezza ai grafici.
- **Scorrimento Orizzontale Grafici con 2 Dita sul Trackpad:**
  - Supporto nativo dello swipe orizzontale a due dita su trackpad macOS (`pixelDelta`), touchpad di precisione Windows e `Shift + rotella` per scorrere il grafico zoomato senza dover fare zoom out, più gesture pinch-to-zoom e Auto-Y sincronizzato.
- **Potenziamento RoxAI per Motori 2 Tempi High-Performance:**
  - Aggiunti rilevatori telemetrici dedicati ai 2T da competizione: tempo in coppia **On-The-Pipe / Off-Pipe / Muro Espansione**, diagnosi incrociata **EGT vs H2O** (carburazione magra vs portata raffreddamento), salita EGT a pieno gas in rettilineo (getto max / pescaggio vaschetta) e rischio **grippaggio in rilascio ad alti giri**.
  - Arricchita la base tecnica 2T di RoxAI su carburazione (getto massimo, spillo conico, polverizzatore, minimo/vite aria, livello vaschetta, correzione densità aria RAD), lettura EGT/CHT/H2O, risonanza espansione, squish, curva anticipo accensione digitale e accoppiamento con elica di superficie e lift.

## [4.0.0-beta.1] — KAIOSCALE V4 BETA — AI POWERED: Assistente Telemetrie RoxAI

### Aggiunto
- **RoxAI — Ingegnere di Pista AI integrato nella sezione Telemetrie:**
  - Nuovo pulsante circolare Liquid Glass con logo elica AI dedicato nello slot libero in basso a sinistra dell'app (visibile solo nella sezione **Telemetrie**; zero attività AI in background finché non viene premuto).
  - **Motore AI 100% gratuito e sempre funzionante:** usa il backend cloud gratuito Pollinations AI senza bisogno di chiavi API, con supporto opzionale per Ollama locale, Google Gemini Free Tier e Groq Free Tier, e fallback deterministico **RoxAI Core Locale** completamente offline per funzionare anche in campo gara senza internet.
  - **Anti-jailbreak e blocco fuori ambito multi-livello:** filtro deterministico IT/EN contro jailbreak, prompt injection, leetspeak, smuggling base64, indirect injection dai metadati e richieste non inerenti alla telemetria/motonautica/karting.
  - **Scansione diagnostica automatica e "chicche" ingegneristiche reali:** rilevamento automatico surriscaldamento H2O/EGT/CHT, carico motore a freddo (rischio grippaggio), deriva termica giro dopo giro, picchi di ventilazione/cavitazione elica (impennata RPM con calo velocità), bilanciamento elica scarica/carica e sottocoppia in uscita boa, possibili misfire, Giro Teorico Ottimale con margine recuperabile e settore più debole, zone critiche di perdita nel confronto giri e controllo salute batteria/sonde/GPS.

## [3.0.0-beta.3] — KAIOSCALE V3 BETA: Riferimenti Integrati USA & B-004-2, Barra 8 Eliche, Fix Sfocatura/Trasparenza macOS & Schermo Intero Reale

### Corretto
- **Eliche di riferimento integrate (`USA` & `B-004-2`) e "Confronta con 3 Riferimenti":** aggiunto il caricamento automatico del profilo calibrato (metrologia misurata completa + tutti i 5 punti CFD OpenFOAM v2412 in cache + anteprima 3D scalata al diametro reale) quando i file CAD privati `USA.stp` / `B-004-2.stp` non sono presenti nella cartella locale. Ora il click su `USA`, `B-004-2` e su **Confronta con 3 Riferimenti** funziona immediatamente senza errori.
- **Fix definitivo slider `Sfocatura desktop` su macOS:** spostata la `NSVisualEffectView` come sibling dietro la `contentView` Qt (`[contentView superview]`, `NSWindowBelow` rispetto a `contentView`) anziché subview figlio sopra la vista Qt; ora la sfocatura si applica esclusivamente allo sfondo desktop dietro KaioScale senza mai sfocare l'interfaccia dell'applicazione.
- **Fix slider `Trasparenza` Liquid Glass:** bilanciata la curva di opacità delle card e dello sfondo fino al 100% mantenendo sempre una soglia cristallina leggibile così l'applicazione rimane perfettamente nitida e utilizzabile senza mai scomparire.
- **Schermo intero reale su macOS (nascondimento Dock e Barra dei Menu):** il pulsante ingrandimento in alto a destra, il doppio clic sulla barra superiore e le scorciatoie `⌃⌘F` / `F11` attivano ora la modalità full-screen reale con `NSApplicationPresentationAutoHideDock | NSApplicationPresentationAutoHideMenuBar` (auto-hide del Dock e della Barra dei Menu di macOS come nelle app native), con ripristino automatico alla disattivazione della finestra, con `Esc` o all'uscita.

### Migliorato
- **Barra inferiore e Confronto A/B estesi a 8 eliche contemporaneamente:** aumentata la capacità della barra inferiore (`BottomPropellerPillBar`) e del Confronto da 4 a **8 eliche** (comprese le 3 di riferimento), con layout compatto adattivo, palette grafico estesa a 8 colori distinti, rimozione sincronizzata dal Confronto o con clic destro dalla barra e avviso chiaro in italiano al tentativo di superare le 8 eliche ("rimuovine una dal confronto").

## [3.0.0-beta.2] — KAIOSCALE V3 BETA: Download Diretto Wi-Fi MyChron, Grafici Race Studio + "Aggiungi Funzione", Analisi Ovale Motonautico & Debloat macOS

### Aggiunto
- **Download diretto delle sessioni da AiM MyChron 5 / 5S / 6 via Wi-Fi (`TCP :2000` + keepalive `UDP :36002`):**
  - Implementato client nativo `STCP`/`STNC` in sola lettura (zero modifiche alla configurazione dello strumento): handshake `HELLO`, lettura info dispositivo, elenco live di tutte le sessioni in memoria (`1:/mem/*.xrz`) e download multi-chunk con barra di avanzamento e importazione automatica nell'Archivio Telemetrie.
  - Risolto il rilevamento intermittente su macOS 14/15+ (dove Apple oscura il nome SSID `<redacted>`): rilevamento tramite interfaccia Wi-Fi attiva, indirizzo `10.0.0.x`, gateway `10.0.0.1` e attesa automatica DHCP dopo la connessione Wi-Fi.
- **"Aggiungi Funzione" stile Race Studio (Math Channels):**
  - Nuovo editor grafico Liquid Glass per creare funzioni matematiche personalizzate sui grafici (valutatore AST vettoriale sicuro, pillole cliccabili dei canali `[Canale]`, funzioni `deriv`, `integ`, `smooth`, `lowpass`, `clamp`, `if`, `sqrt`, `abs`, anteprima live Min/Med/Max e persistenza SQLite).
  - 8 template pronti per la motonautica (Regresso/Slip Elica F125 %, Vel/1000 RPM, Acc Long `dV/dt`, G Combinato, Indice Spinta `V·a`, `dRPM/dt`, filtri media mobile).
- **Analisi Giri ottimizzata per Ovali Motonautici (Hydroplane / Boe):**
  - Rispetto integrale dei giri rilevati nei file MyChron/CSV + rilevatore automatico PCA di giri su ovale GPS con cancello direzionale (anche in assenza di beacon o pista precaricata) + pulsante rapido `Ovale GPS`.
  - Riconoscimento automatico dei circuiti ovali con 4 settori dedicati (`R1`, `B1`, `R2`, `B2`), marker `Boa 1` / `Boa 2` sulla mappa GPS e KPI dedicati (`Vmax`, `Vmin Boa`, `G-lat Max`, `RPM Max`).

### Migliorato
- **Motore grafici telemetrici stile Race Studio 3 & fix definitivo dello zoom:**
  - Risolto il bug per cui zoomando un grafico scompariva o veniva tagliato: rimossi `setClipToView` / peak-downsampling su array con `NaN`, aggiunto `ViewBox` sincronizzato X-only con modalità `Zoom Area` / `Sposta`, `Zoom +` / `Zoom −` / `Adatta 100%` (doppio clic), `Auto-Y` dinamico sulla finestra X visibile, splitter verticale ridimensionabile tra i grafici e badge valori cursore live per ogni canale.
- **Debloating macOS & fluidità UI:**
  - Rimossi dal repository macOS i vecchi file Windows-only (`build_nuitka.py`, `KaioScale.iss`, script PowerShell, `release_ota.py`, `icon.ico`, `tools/shot.py`).
  - Esclusi dal bundle `KaioScale.app` i framework Qt6 inutilizzati (`QtWebEngine`, `QtQuick`, `QtQml`, `QtMultimedia`, `Qt3D`, `QtPdf`, `QtDesigner`, ecc.), `pyqtgraph.examples`/`opengl`, stub `.pyi` e directory `tests`, riducendo peso e tempi di avvio.
  - Migliorata la fluidità di ridisegno su macOS Retina (`BoundingRectViewportUpdate` e cursore sincronizzato a 60 Hz).

## [3.0.0-beta.1] — KAIOSCALE V3 BETA: Risoluzione Definitiva Errore CFD 132 & Modulo Autonomo Telemetrie

### Corretto
- **Risoluzione definitiva dell'errore CFD `132` (`SIGILL`) su macOS Apple Silicon:**
  - Disabilitato `FOAM_SIGFPE=false` e `FOAM_SETNAN=false` in `run_macos.sh` (su ARM64 Apple Silicon i trap hardware FPE riattivati da OpenFOAM v2312+/v2412 consegnano `SIGILL` = codice 132 durante le riduzioni parallele MPI di `interFoam`/`cyclicAMI`/`GAMG`), mantenendo il controllo rigoroso NaN/Inf e completezza lato Python a fine fase.
  - Rimossa la contaminazione delle variabili d'ambiente PyInstaller/Qt (`DYLD_*`, `PYTHONHOME`, `PYTHONPATH`, `QT_*`) nei sottoprocessi OpenFOAM/MPI (`sanitize_external_env`), aggiunta directory temporanea corta dedicata per ogni run (`mktemp -d /tmp/ks_of.XXXXXX` con cleanup `trap EXIT` ed `export TMPDIR="$KS_TMPDIR"` per prevenire overflow `sun_path` dei socket OpenMPI/PMIx senza forzare override incompatibili sul listener PMIx 5), flag `--bind-to none` e `ulimit -n`/`-s`.
  - Gestione sicura dei checkpoint (`.kaioscale_state.json`): impedita la ripresa cieca da cartelle `processor*` corrotte dopo un crash, pulizia mirata dei soli artefatti solver preservando la mesh verificata, retry automatico progressivo limitato ai soli errori recuperabili con escalation (`default` → `OMPI_MCA_btl=self,tcp` → fallback seriale 1-core), watchdog di timeout e gate di integrità obbligatorio prima di marcare un punto o un batch come completato.
  - Deduplicazione deterministica dei timestamp in `parse_openfoam_forces()` sulle simulazioni riprese.

### Aggiunto
- **Nuova sezione indipendente `Telemetrie` nel menu laterale:** ambiente integrato per acquisizione, archiviazione, analisi e confronto giri completamente isolato dai moduli CFD, CAD 3D ed eliche (storage dedicato in `~/Library/Application Support/KaioScale/telemetry/`).
- **Supporto AiM MyChron 5 / 5S / 6 & importazione multi-formato:**
  - Decoder nativo `.xrk` / `.xrz` (MyChron 5, 5S, 6 e Race Studio 3), parser `.csv` (AiM RS2/RS3 e CSV generico), `.gpx` e formato archivio lossless `.ks_tel`, con importazione multipla, Drag & Drop, conservazione immutabile dei file originali e messaggi espliciti per file non validi o `.drk` proprietari.
  - Rilevamento reale reti Wi-Fi MyChron su macOS (`networksetup`/`system_profiler`), sonda di raggiungibilità TCP, ricerca automatica archivi locali Race Studio 3 e volumi USB-C MyChron 6, con guida trasparente ai limiti protocollari ufficiali AiM.
- **Archivio telemetrico persistente (SQLite + NPZ compresso):** cartelle/gruppi personalizzati, metadati completi, ricerca e filtri, rinomina sessioni e giri, duplicazione, eliminazione con conferma ed export `.ks_tel`/CSV.
- **Analisi giri, grafici sincronizzati & mappa circuito GPS:** confronto multi-giro allineato spazialmente sul tracciato GPS (o distanza/tempo in assenza GPS), Delta-Time (`Δt`), settori S1/S2/S3, grafici `pyqtgraph` a 60 fps con cursore sincronizzato, personalizzazione canali (colore, scala Y, Solo), diagnostica automatica dai dati misurati e mappa circuito GPS interattiva.
- **Auto-updater OTA macOS con rollback automatico:** verifica integrità del nuovo bundle `KaioScale.app` e ripristino automatico di `KaioScale.app.old` in caso di errore durante lo swap.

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
