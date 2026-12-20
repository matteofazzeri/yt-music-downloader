# yt-music-downloader - Planned Updates Roadmap

Questo documento traccia le funzionalità discusse e pianificate per l'evoluzione dell'applicazione da semplice downloader a un vero e proprio player musicale locale (stile Spotify) con un backend intelligente.

## 📝 Fase 0: Logging e Monitoraggio (Prerequisito)

Obiettivo: Implementare un sistema di log strutturato per monitorare le prestazioni, tracciare le chiamate API esterne e facilitare il debug, prima di introdurre il DB.

- [X] **Setup Modulo Logger**: Creare `api/logger.py` usando il modulo standard `logging` di Python.
- [X] **Output Multiplo**: Configurare il logger per scrivere sia su console (stdout) che su un file rotante (es. `logs/app.log` con `RotatingFileHandler` per evitare file infiniti).
- [X] **Formattazione**: Ogni riga di log deve includere Data, Ora, Livello (INFO, WARNING, ERROR) e il modulo (es. `[2026-12-13 15:30:00] [INFO] [music.py] - Fetching album X`).
- [X] **Refactoring**: Sostituire i `print()` sparsi nel codice con le chiamate `logger.info()`, `logger.error()`, ecc.
- [X] **Log Specifici**:
  - Aggiungere un log prima e dopo ogni richiesta a MusicBrainz (per misurare i tempi).
  - Loggare il tempo totale impiegato da `preview_artist` alla fine della funzione.
  - Loggare i task in background (inizio download, fine download, errori).

## 🏗️ Fase 1: Database Locale e Caching (Backend)

Obiettivo: Ridurre le chiamate alle API esterne (MusicBrainz/YouTube), velocizzare l'app e tenere traccia dello stato della libreria.

- [X] **Setup SQLite**: Creare `api/database.py` e inizializzare `library.db`.
- [X] **Schema Tabelle**:
  - `artists`: `id`, `name`, `last_checked`, `check_interval` (per il demone), `image_url`.
  - `albums`: `id`, `artist_id`, `title`, `type`, `year`, `cover_url`.
  - `tracks`: `id`, `album_id`, `title`, `duration`, `file_path` (se scaricato), `is_downloaded`.
- [X] **Caching Logic**: Modificare l'endpoint `/api/search` in `api/server.py`. Se l'artista è nel DB, restituire i dati da lì (istantaneo). Se non c'è, chiamare MusicBrainz, salvare nel DB e restituire.
- [X] **Integrazione File Locali**: Aggiornare `download_audio()` in `music.py` per salvare il percorso del file (`file_path`) nel DB una volta completato il download.

## 🔄 Fase 2: Ricerca Selettiva e Download (Full-Stack)

Obiettivo: Implementare il flusso "Search -> Preview -> Select -> Download".

- [X] **Backend**: Aggiungere `POST /api/search` che restituisce album e tracce senza scaricare.
- [X] **Backend**: Modificare `POST /api/download` per accettare `{ "mode": "selection", "tracks": [...] }`.
- [X] **Frontend**: Creare `PreviewModal.vue` o una vista dedicata per mostrare gli album trovati con checkbox e tracce espandibili.
- [X] **Frontend**: Permettere l'invio della lista di tracce selezionate al backend.

## ⏱️ Fase 3: Demone di Aggiornamento (Backend)

Obiettivo: Controllare in background se ci sono nuovi album degli artisti nel DB.

- [ ] **Setup Scheduler**: Aggiungere `APScheduler` (o un task asincrono in FastAPI) per eseguire un job periodico.
- [ ] **Logica di Backoff Esponenziale**:
  - Se non ci sono novità, raddoppiare `check_interval` (1 giorno -> 2 -> 4 -> 8 -> 16 -> max 30 giorni).
  - Se ci sono nuovi album, resettare a 1 giorno e aggiornare il DB.
- [ ] **Notifiche (Opzionale)**: Valutare come notificare l'utente (es. un badge nella UI).

## ⚡ Fase 3.5: Coda di Pre-Fetch e Scheduling Intelligente (Backend)

Obiettivo: Velocizzare la ricerca pre-caricando i dati in background durante i momenti di inattività, aggirando i limiti dell'API di MusicBrainz.

- [ ] **Database**: Aggiungere la tabella `prefetch_queue` (`id`, `artist_name`, `status`, `created_at`).
- [ ] **API**: Creare `POST /api/prefetch` per aggiungere artisti alla coda e `GET /api/prefetch` per vedere lo stato.
- [ ] **Worker di Pre-Fetch**: Creare un task asincrono che consuma la coda. Questo worker deve:
  - Chiamare `preview_artist` e salvare i risultati nel DB.
  - Rispettare il rate-limit di MusicBrainz.
- [ ] **Scheduling (Idle Detection)**:
  - Tracciare l'ultima richiesta API dell'utente (`last_user_activity`).
  - Il worker di pre-fetch processa la coda **solo** se l'utente è inattivo da più di 5 minuti.
- [ ] **Scheduling (Quiet Hours)**:
  - Configurare una fascia oraria (es. 02:00 - 06:00) in cui il worker può processare la coda a piena velocità, indipendentemente dall'attività dell'utente.
- [ ] **UI (Frontend)**:
  - Aggiungere un pulsante "Aggiungi alla coda in background" nella modale di ricerca.
  - Una piccola sezione (o icona) che mostra lo stato della coda di pre-fetch (es. "3 artisti in attesa di analisi").

## ⚡ Fase 3.5a: Coda di ricerca in background e centro notifiche (Full-Stack)

Obiettivo: non bloccare l'UI sulle ricerche MusicBrainz lente e notificare il completamento di ricerche e download.

- [X] **Coda di ricerca dedicata**: `POST /api/search` risponde 200 con la cache, altrimenti accoda un job `mode: "search"` e risponde 202 con deduplica case-insensitive dei job in attesa/in esecuzione; worker dedicato separato dalla coda download e lock condiviso sulle chiamate MusicBrainz di `api/music.py`.
- [X] **Job di ricerca**: risultato `{artist, releases, tracks}` o `error: "Artist not found"`, esposto da `GET /api/jobs` con log; notifiche `search_done` / `search_error`.
- [X] **Notifiche download**: `download_done` / `download_error` con target; tabella `notifications` e API `GET /api/notifications`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all`.
- [X] **UI**: campanella nel header con badge non lette, dropdown con stato letto/non letto e "Mark all as read", polling 5s solo con tab visibile, toast per nuove notifiche con azione "Apri" verso PreviewModal; DownloadForm non bloccante con lista compatta delle ricerche in coda.

## 🔄 Fase 3.5b: Refresh manuale artista e indicatore attività compatto

- [ ] **Refresh manuale**: pulsante "Aggiorna" nella pagina artista (e nel PreviewModal) che forza una nuova ricerca MusicBrainz bypassando la cache TTL (`POST /api/search` con `force: true` o `POST /api/artists/{id}/refresh`), per fetchare nuovi album senza aspettare il demone (Fase 3).
- [ ] **Indicatore attività compatto**: sostituire la lista persistente "Search queue" nel pannello Add music con un pulsante icona + badge contatore (stesso pattern della campanella) che apre un popover con i soli job attivi (search + download); i completati restano nelle notifiche.
- [ ] **Storico job**: i job completati da più di N minuti escono da `/api/jobs` (o passano a storico limitato in memoria).

## 🎵 Fase 4: Player e UX (Frontend)

Obiettivo: Rendere l'esperienza d'uso fluida e "desktop-like".

- [X] **Titolo Dinamico**: Aggiornare `document.title` con "Titolo - Artista" quando cambia la traccia.
- [X] **Media Session API**: Integrare l'API in `Player.vue` per mostrare i controlli nativi di Windows/Linux e i metadati (artwork incluso).
- [X] **Controlli Volume**: Aggiungere slider volume e pulsante Mute nel player.
- [X] **Shuffle e Repeat**: Aggiungere la logica per riproduzione casuale e ripetizione (traccia/album).
- [X] **Scorciatoie da Tastiera**: Implementare `Space` (Play/Pausa), `ArrowRight` (Next), `ArrowLeft` (Prev).
- [X] **Brano in Riproduzione**: Evidenziare la traccia attiva in Home, Album, Ricerca, Artisti e Preview.
- [X] **Coda Visiva**: Pannello laterale con la coda, salto diretto, rimozione dei brani non in riproduzione e riordino con frecce ↑/↓.
- [X] **Indicatori UI**: Nella ricerca/viste album, mostrare un check verde per le tracce/album già scaricati.

## 🎨 Fase 4.5: Night Gallery visual direction (UI polish)

- [X] **Tipografia**: Space Grotesk Variable per wordmark, titoli pagina/album/artista/playlist e Song Detail; Inter per body/metadata; numeri tabulari su durate, contatori, indici e tempi del player; font bundle locale via Fontsource.
- [X] **Spaziatura editoriale**: header pagina ad aria con padding verticale 24–32px, righe più ariose, chip/metadati a 12px, titoli lunghi clamps a due righe.
- [X] **Card e copertine**: pannelli `#181818` con hairline `white/10`, padding 20px, radius 12px, cover-first; fallback iniziali/nota SVG; AlbumView con copertina protagonista 208/240px e gerarchia meta/Play/Shuffle; SongDetailModal con cover protagonista, pannello lyrics dedicato e sheet full-screen sotto `sm`.
- [X] **Micro-interazioni e polish**: lift 2px + zoom 1.02 in-mask su hover/focus-within (disattivati con `prefers-reduced-motion`), FAB play rivelato su hover/focus-within, Home con Play/Shuffle disabilitati se vuota, bio clampata con "Mostra tutto"/"Mostra meno" senza scroll annidato, PlaylistView mobile con toggle Edit/Done e cuore sempre visibile, cue play su `focus-visible` in AlbumView.

## ❤️ Fase 5: Funzionalità Extra

- [X] **Liked Songs**: Aggiungere una tabella `favorites` nel DB e un cuore accanto a ogni traccia per salvare i brani preferiti in una playlist "Liked Songs".
- [X] **Storage staging → library**: Separare la directory di download (staging) dalla libreria scansionata/riprodotta, con copia atomica configurabile (`copy_existing`, rimozione staging) e sync CLI (`--sync-library`).
- [X] **SMB/Jellyfin**: Supportare path UNC o drive mappati come `library_dir`, con fallimenti di copia non bloccanti e riscansione Jellyfin manuale/schedulata documentata.
- [ ] **Cover Art**: Implementare il recupero e il salvataggio delle immagini degli artisti e delle copertine degli album nel DB durante la ricerca. Se mancano (es. album non ancora scaricati), usare un gradiente colorato generato in base al nome dell'artista (già implementato parzialmente nel frontend). Copertine album fatte: `cover_url` popolato da Cover Art Archive in `preview_artist`, salvato nel DB, esposto da `/api/library` (con fallback dall'MBID) e usato in AlbumView/ArtistsView/SearchView con fallback gradiente; immagini artisti ancora mancanti.

## 📁 Fase 6: Playlist Personalizzate (Full-Stack)

Obiettivo: Permettere all'utente di creare raccolte musicali personalizzate (es. "Musica per lavorare", "Best of 2000s").

- [X] **Database (Backend)**:
  - Aggiungere la tabella `playlists`: `id`, `name`, `created_at`.
  - Aggiungere la tabella `playlist_tracks`: `playlist_id`, `track_id`, `position` (intero per mantenere l'ordine), indice su `(playlist_id, position)`.
- [X] **API (Backend)**:
  - `GET /api/playlists`: Restituisce la lista di tutte le playlist.
  - `POST /api/playlists`: Crea una nuova playlist.
  - `GET /api/playlists/{id}`: Restituisce i dettagli e le tracce di una playlist risolte contro la libreria (le tracce non più presenti vengono saltate).
  - `POST /api/playlists/{id}/tracks`: Aggiunge una traccia alla playlist (calcolando la posizione finale, idempotente).
  - `DELETE /api/playlists/{id}/tracks/{track_id}`: Rimuove una traccia e compatta le posizioni.
  - `PUT /api/playlists/{id}/order`: Accetta un array di ID per riordinare le tracce e valida che siano gli stessi.
  - `PATCH` / `DELETE /api/playlists/{id}`: Rinomina o elimina una playlist.
- [X] **UI (Frontend)**:
  - **Sidebar**: Aggiungere una sezione "Playlists" con "New playlist" e l'elenco dell'utente.
  - **Aggiunta rapida**: Aggiungere un'icona accanto a ogni canzone (in Library, Liked Songs, SearchView, AlbumView) che apre un menu con le playlist esistenti + "New playlist".
  - **Vista Playlist**: Un componente simile ad `AlbumView` ma per le tracce della playlist, con Play/Shuffle, rinomina, cuore, rimozione e riordino con frecce ↑/↓.
  - **Creazione**: Un pulsante "New playlist" nella sidebar con prompt per il nome.

## 🎼 Fase 6.5a: Song Detail / Now Playing + testi on-demand

- [X] Track key canonico (MBID / local:relpath) e mapping in /api/library; favorites e playlist usano lo stesso id.
- [X] Tabella lyrics (cache LRC/plain/instrumental) e GET /api/tracks/{key} + GET /api/tracks/{key}/lyrics.
- [X] Provider LRCLIB con User-Agent, timeout e fallback; (ytmusicapi come fallback opzionale).
- [X] SongDetailModal: modale centrata accessibile (90vh/max-w-5xl, colonna info + pannello lyrics su desktop, sheet full-screen sotto sm), cover, titolo, artista/album cliccabili, like, playlist, lyrics sincronizzati, credits di base.
- [X] Apertura da click traccia e dal blocco cover/titolo/artista del Player; precedenza `cover_url`; seek da riga lyrics; focus trap, Escape/click esterno e ritorno focus; stato "Updating..." solo durante il polling.

## 🏷️ Fase 6.5b: Metadata enrichment persistente

- [X] MusicBrainz: generi/tag, release date, credits/relazioni, label/country; Last.fm: bio, tag, similar artists.
- [X] Tabelle track_meta, genres/track_genres, artist_meta, album_meta; job di backfill con throttle e cache negativa.
- [X] API dettaglio arricchita; UI chips generi/credits/bio.

## 🔔 Fase 6.6: Gestione notifiche

- [ ] **Elimina notifica**: pulsante × per singola notifica; azione "Elimina lette".
- [ ] **Auto-scadenza 24h**: cleanup all'avvio e periodico (es. ogni ora) che elimina le notifiche con `created_at` più vecchio di 24h.
- [ ] **Azioni dirette**: per `search_done`, oltre ad "Apri preview", opzione "Vai all'artista"; per `download_done`, link all'album/traccia.

## 🎭 Fase 6.7: Catalogo artisti esteso (scaricati + in cache)

- [ ] **Artists list unificata**: `/api/artists` unisce artisti con tracce in libreria (scaricati) e artisti presenti solo nel DB cache (ricercati ma non scaricati), con `is_downloaded`, `album_count`, `track_count`, `cover_url`.
- [ ] **Stile spento**: gli artisti non scaricati appaiono con cover desaturata/opacità ridotta e bordo diverso per distinguerli a colpo d'occhio.
- [ ] **Tasto download**: sugli artisti non scaricati il pulsante primario è Download (apre la vista artista in modalità selezione, riusando la logica PreviewModal/checkbox), non il cuore (che resta sulle singole tracce preferite).
- [ ] **ArtistView anche per non scaricati**: la pagina artista funziona se l'artista è in cache (mostra album/tracce dal DB con azioni di download) e se non è in cache (avvia la ricerca in background, come da Fase 3.5a).
- [ ] **Download album/tracce dalla pagina artista**: pulsante "Scarica album" sulle card album e "Scarica traccia" sulle righe quando l'artista non è scaricato; per gli artisti già in libreria resta Play/Shuffle.

## 🧭 Fase 6.8: Vue Router e caricamento dati per-rotta (scalabilità) — prima della Fase 7

Obiettivo: sostituire il fetch unico `/api/library` al boot con route dedicate e caricamento lazy/paginato, così l'app regge centinaia di artisti e migliaia di tracce senza scaricare tutto all'avvio.

- [ ] **Vue Router**: installare `vue-router`; route `/`, `/artists`, `/artists/:id`, `/albums/:id`, `/tracks`, `/liked`, `/playlists`, `/playlists/:id`, `/search?q=`. Navigazione con `RouterLink`/`RouterView`.
- [ ] **Stato player persistente**: `playQueue`, `currentIndex`, player, coda, notifiche e ricerca live restano in `App.vue` fuori dalle route, così la riproduzione continua tra le pagine.
- [ ] **Backend paginato**:
  - `GET /api/artists?offset&limit&q=` → lista leggera (`id`, `name`, `is_downloaded`, `album_count`, `track_count`, `cover_url`).
  - `GET /api/artists/{id}` → dettaglio con album (e tracce dell'album selezionato); niente tutte le tracce del mondo.
  - `GET /api/albums/{id}` → tracce dell'album.
  - `GET /api/tracks?offset&limit&q=&sort=` → lista paginata per la vista "Tutte le tracce".
  - `GET /api/search?q=&offset&limit` → ricerca locale lato server (artisti/album/tracce) paginata; sostituisce il filtro client su tutto l'array.
  - `/api/library` resta per compatibilità/test e per costruire code su richiesta (es. `?ids=`), ma la UI non lo chiama più al boot.
- [ ] **Coda costruita dalla rotta**: il play costruisce `playQueue` dai dati della rotta corrente (album → tracce album; artista → tracce artista; "tutte le tracce" → lista paginata caricata). In alternativa endpoint `POST /api/queue` opzionale.
- [ ] **Cache client leggera**: tieni in memoria i dati già caricati per rotta (artisti, album) per evitare refetch tornando indietro, senza pre-caricare tutto al boot.
- [ ] **Deep-link e refresh**:刷新 su `/artists/:id` o `/albums/:id` funziona; 404 pulito per id inesistenti; il fallback SPA (Fase 8) deve servire tutte le route (`history: true`).
- [ ] **Test**: navigazione tra route, deep-link/refresh, player persistente al cambio pagina, paginazione artisti/tracce, ricerca locale paginata.

## 🎨 Fase 7.5: Playlist automatiche (dopo Fase 7 / play history)

- [ ] Regole deterministiche: genere (track_genres), decade (release_date), “scoperte” via artisti simili Last.fm, “On Repeat”/recenti da play history.
- [ ] Endpoint /api/auto-playlists e sezione “Made for you” in Home; opzione “salva come playlist”.
- [ ] Niente LLM: query SQL + regole; per mood/BPM solo se si aggiunge Essentia in locale (opzionale).

## 🏠 Fase 7: Home Page Dinamica e Statistiche d'Ascolto (Full-Stack)

Obiettivo: Trasformare la Home da una lista piatta a una dashboard personalizzata che mostra la cronologia e i gusti dell'utente.

- [ ] **Database (Backend) - Tracciamento**:

  - Aggiungere la tabella `play_history`: `id`, `track_id`, `played_at` (timestamp) per tracciare ogni ascolto.
  - Nella tabella `tracks`, aggiungere i campi `play_count` (intero) e `last_played` (timestamp) per ottimizzare le query.
- [ ] **API (Backend)**:

  - `POST /api/history`: Endpoint chiamato dal frontend quando una canzone parte (dopo 10-15 secondi di ascolto) per registrare l'evento.
  - `GET /api/home`: Endpoint unico che restituisce un JSON con tutte le sezioni della Home (recenti, top 50, ultimi aggiunti, top artisti).
- [ ] **Frontend (HomeView.vue)**:

  - **Carosello Orizzontale**: Sezione "Ascoltati di recente" con scroll orizzontale delle card degli album/tracce.
  - **Playlist Automatiche**: Card per "I tuoi preferiti" (Top 50) e "On Repeat" (più ascoltati della settimana).
  - **Griglia Artisti Top**: Una griglia di card degli artisti più ascoltati.
  - **Saluto Dinamico**: Titolo che cambia in base all'ora del giorno (es. "Buongiorno", "Buonasera").
- [ ] **Suggerimenti Base (Content-Based)**:

  - Sezione "Più di [Artista]" nella Home per suggerire altri album dell'artista ascoltato di recente.
  - Sezione "Aggiunti di recente" basata sulla data di download dei file.

  ## 📱 Fase 8: Mobile UI/UX e PWA (Full-Stack)

  Obiettivo: rendere l'app usabile da telefono in LAN, con layout mobile-first e installabile come PWA, senza riscrivere il backend.


  - [ ] **Serving produzione**: montare `frontend/dist` in FastAPI (`StaticFiles` + fallback SPA su `/`), così un solo processo (`python api/server.py --host 0.0.0.0`) serve app + API su LAN. Documentare in README.
  - [ ] **Layout responsive (< 640px)**:
    - Sidebar → drawer/hamburger o bottom nav (Home, Artists, Search, Queue).
    - Player: mini-player compatto + vista espandibile a schermo intero (copertina, controlli, progress, volume).
    - Track row: riduzione a titolo + artista + durata; niente colonne album; tap target ≥ 44px.
    - QueuePanel → bottom sheet a schermo intero; PreviewModal → sheet full-screen.
    - Header ricerca sticky a piena larghezza.
  - [ ] **Touch e accessibilità**:
    - Play sulle card sempre visibile su touch (niente hover-only); focus ring su tastiera.
    - Aree di tocco minime 44×44, gesture di chiusura per drawer/sheet.
    - Safe area: `env(safe-area-inset-bottom)` sul player; `viewport-fit=cover` nel meta.
  - [ ] **PWA**:
    - `manifest.webmanifest` (name, short_name, theme_color `#121212`, background_color `#121212`, display `standalone`, icone 192/512, apple-touch-icon).
    - Service worker (`vite-plugin-pwa`) per shell offline e precache asset; strategia network-first per `/api`.
    - Meta: theme-color, apple-mobile-web-app-capable, viewport-fit.
  - [ ] **Test**:
    - Emulazione dispositivi in DevTools + test reale da telefono in LAN.
    - Lighthouse mobile (performance/accessibilità/PWA installabile).
    - Smoke test: play da lista, coda, preview/download, ricerca.

  ## 📲 Fase 9 (opzionale): App nativa con Expo

  Obiettivo: app Android/iOS separata che consuma la stessa API FastAPI.

  - [ ] Nuovo progetto Expo in `mobile/` (React Native) che parla con il backend REST esistente.
  - [ ] Schermate: libreria, artisti/album, ricerca/preview, player, coda.
  - [ ] Nota: se il backend viene esposto fuori dalla LAN, aggiungere autenticazione (token) prima.
  - [ ] Il backend non cambia; CORS resta necessario solo per Expo web.

---

*Nota per l'agente (OpenCode / Cline): Usa questo file per orientarti sulle prossime feature da implementare. Implementa una fase alla volta, testa e fai commit con messaggi descrittivi (es. `feat: implement sqlite caching layer`). Aggiorna questo file spuntando le voci completate `[x]`.*
