---
name: yt-music-downloader
description: A dark, Spotify-style local music library that turns an artist into tagged MP3s and plays them back.
colors:
  spotify-green: "#1db954"
  spotify-green-bright: "#1ed760"
  ink: "#000000"
  charcoal: "#121212"
  panel: "#181818"
  muted: "#b3b3b3"
  white: "#ffffff"
typography:
  display:
    fontFamily: "Space Grotesk Variable, Space Grotesk, Segoe UI, system-ui, sans-serif"
    fontSize: "3rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Space Grotesk Variable, Space Grotesk, Segoe UI, system-ui, sans-serif"
    fontSize: "1.875rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.025em"
  title:
    fontFamily: "Space Grotesk Variable, Space Grotesk, Segoe UI, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Inter, Segoe UI, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0em"
  label:
    fontFamily: "Inter, Segoe UI, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "0.3em"
rounded:
  md: "6px"
  lg: "8px"
  xl: "12px"
  2xl: "16px"
  full: "9999px"
spacing:
  xxs: "4px"
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.spotify-green}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  button-primary-hover:
    backgroundColor: "{colors.spotify-green-bright}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  input-search:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.full}"
    padding: "8px 16px"
  input-field:
    backgroundColor: "rgba(0, 0, 0, 0.3)"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  nav-item-active:
    backgroundColor: "rgba(255, 255, 255, 0.1)"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  nav-item:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  track-row:
    backgroundColor: "transparent"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
  card:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.white}"
    rounded: "{rounded.xl}"
    padding: "20px"
  chip:
    backgroundColor: "rgba(255, 255, 255, 0.1)"
    textColor: "{colors.muted}"
    typography: "{typography.body}"
    rounded: "{rounded.full}"
    padding: "2px 8px"
---
# Design System: yt-music-downloader

## Overview

**Creative North Star: "The Record Shelf"**

yt-music-downloader is a dim listening room with a record shelf down the side. The collection is always visible, browsable, and owned; warmth comes from album art and the act of collecting rather than from wood, paper, or texture. The shelf is an organizing metaphor, not a material one.

The interface is a Spotify-style dark shell: an ink-black sidebar, a charcoal canvas, slightly lighter panels, white type, and one saturated green signal. Chrome stays quiet so covers and track names carry the room. Loud color, neon glow, glassmorphism, and literal skeuomorphism are explicitly rejected; depth is tonal, not atmospheric.

Interaction is direct and physical in feel: click a row to play, hover artwork to reveal a green play button, open a release to select tracks. Surfaces are soft and generous where artwork and section headers live, and compact in dense track lists.

**Key Characteristics:**

- One green signal (#1db954) for playback, download, confirmation, and focus; no second accent.
- A three-step tonal stack: ink sidebar (#000000), charcoal canvas (#121212), panel (#181818).
- White primary type, muted gray (#b3b3b3) metadata, and uppercase tracked eyebrows.
- Flat surfaces separated by 1px white/5–white/10 hairlines; shadows only for hover play buttons and modals.
- Artwork leads; chrome recedes.

## Colors

A near-black, low-chroma shell with one saturated green signal.

### Primary

- **Spotify Green** (#1db954): Playback, download, downloaded checkmarks, active shuffle/repeat, focus borders, range accents, and the primary submit button.
- **Spotify Green Bright** (#1ed760): Hover state for green buttons and card play buttons only.

### Neutral

- **Ink Black** (#000000): Sidebar surface and the darkest inset wells.
- **Charcoal** (#121212): App canvas behind the main content.
- **Panel Charcoal** (#181818): Cards, search field, player bar, download panel, and modal surface.
- **Muted Gray** (#b3b3b3): Secondary text, metadata, inactive navigation, eyebrows, and counts.
- **White** (#ffffff): Primary text, active navigation, section headings, and the player play button.

### Functional Status (not brand tokens)

- **Error**: red-300 text on red-500/10 for inline errors and failed job chips.
- **Running**: amber-300 text on amber-400/15 for in-progress jobs.
- **Done / Downloaded**: accent green on accent/15.
- **Queued**: muted gray on white/10.

### Named Rules

**The One Signal Rule.** Green means action or confirmed state: play, download, downloaded, active shuffle/repeat, focus. Never use it decoratively or for large surfaces.

**The Tonal Stack Rule.** Build hierarchy by stepping #000000 → #121212 → #181818, not by adding color or shadow.

## Typography

**Display / Body / Label Fonts:** Space Grotesk for page, album, artist, playlist, and search titles, the "yt-music-downloader" wordmark, and the Song Detail modal title; Inter for everything else, including track rows, buttons, metadata, chips, and uppercase eyebrows. Both are bundled locally through Fontsource (`@fontsource-variable/space-grotesk` and `@fontsource/inter`) and imported in `src/main.js`; `--font-display` and `--font-sans` are declared in the Tailwind `@theme` block. Space Grotesk tops out at weight 700.

### Hierarchy

- **Display** (Space Grotesk 700, 2.25–3rem, line-height ~1, tracking -0.025em): Album titles and modal titles; long titles wrap or clamp to two lines instead of truncating.
- **Headline** (Space Grotesk 700, 1.875rem, line-height 1.1, tracking -0.025em): Page titles in Home, Liked Songs, Artists, Playlists, and Search.
- **Title** (Inter 600, 1.125rem/18px): Section subheads and card titles; Preview modal artist title uses Space Grotesk 700 24px.
- **Body** (Inter 400–500, 0.875rem/14px): Track rows, inputs, buttons, and the player track title.
- **Label** (Inter 600, 11px, uppercase, 0.2–0.3em tracking): Eyebrows such as "Your library", "Browse", "Preview", "Jobs", and song-detail section labels; chips and non-eyebrow metadata sit at 12px in normal case.
- Tabular numerals (`tabular-nums`) for track numbers, durations, counters, player times, and counts.

### Named Rules

**The Eyebrow Rule.** Uppercase, widely tracked labels introduce sections and panels; they never carry body copy.

## Layout

The app is a fixed frame: a full-height flex column where the 288px sidebar and 96px player stay put and only the main column scrolls. The main column has a sticky, blurred search header (px-6 py-4) above a `px-5 pb-8 sm:px-8` content area. Content width is fluid; the player centers its contents at a maximum of 1600px. Track lists use a 4px vertical rhythm and airier 10px row padding; cards use 20px gaps and 20px padding, and section headers use 24px (`sm`: 32px) vertical padding with generous eyebrow, title, and meta spacing.

Breakpoints are Tailwind defaults: sm 640px, md 768px, lg 1024px. Artist and album grids run 2 columns by default, 4 at md, and 5 at lg. Library rows progressively reveal the artist at sm and the album at md; the volume cluster hides below sm. Below sm the player shrinks its cover to 40px, keeps title and artist fluid, and shows only previous, play, and next in the transport row; shuffle, repeat, queue, and volume are hidden. Below sm PlaylistView also shows an Edit/Done toggle that reveals the per-row reorder and remove controls while the heart stays visible; from sm up those controls are always present. The sidebar is always visible and has no mobile drawer (full mobile shell layout is tracked in PLANNED-UPDATES Fase 8).

Spacing scale: 4 / 8 / 12 / 16 / 24 / 32px.

### Named Rules

**The Fixed Frame Rule.** The sidebar and player never scroll away; only the shelf (main content) moves.

## Elevation & Depth

Flat with tonal layers. There are no ambient card shadows: depth comes from the surface stack and hairline borders (white/5, white/10). Shadows appear only where an element physically lifts above the shelf: the hover play button on cards (`shadow-lg`) and the Preview / Song Detail modals (`shadow-2xl`). Artwork itself lifts without a shadow: cards use a 2px translate on the cover wrapper and a 1.02 scale on the image inside its clipped mask on hover or focus-within. The sticky header and player use backdrop blur to separate themselves from scrolling content, and inset wells use black/20–black/30.

**Shadow Vocabulary**

- `shadow-lg` — floating play button over artwork.
- `shadow-2xl` — preview and Song Detail modals.

### Named Rules

**The Lift-Only Rule.** Shadows are reserved for controls and overlays that float above the shelf: play buttons over artwork and modals. Cover lift is expressed by a 2px translate and a 1.02 in-mask zoom, never by an ambient card shadow; everything else gets a hairline border.

## Shapes

Soft but restrained. Rows, buttons, inputs, nav items, and small wells use a 6px radius; panels, album art, and release rows use 8px; artist and album cards and the download panel use 12px; the preview and desktop Song Detail modals use 16px (Song Detail is edge-to-edge full-screen below sm). Pills are full-round: the search field, count chips, status chips, and circular play buttons. Borders are 1px white/5 or white/10; there are no heavy strokes. Artwork is clipped to its container radius: artist placeholders are circular, album art is square with an 8px radius.

### Named Rules

**The Cover Leads Rule.** Artwork gets the largest, softest shape on screen; controls stay at 6–12px radii so covers remain the hero.

## Components

### App Shell & Sidebar

A fixed black record shelf. The sidebar is 288px wide with the ink surface, a white/5 right border, 16px padding, and a 16px gap between sections. The brand mark is a 36px green circle with a black 20px note-icon SVG beside an 18px bold, tight wordmark. Nav items are full-width, 6px-radius, 8px/12px padding, 14px medium; active items use white/10 on white text, inactive items use muted gray and move to white/5 on hover. A scrollable stack of two 12px-radius panels at 60% panel opacity holds Playlists and Your artists. The Playlists panel pairs an uppercase Playlists eyebrow with a small ghost "+ New playlist" button that prompts for a name; playlist rows show the truncated name and a 12px tabular muted count, take white/10 with white text plus `aria-current="page"` when open, and otherwise stay muted with white/5 hover. Your artists keeps the existing plain name rows.

### Search Field

A quiet pill that floats over the shelf, with a notification bell at the header's right edge. The header is sticky with an 80% canvas background, backdrop blur, and a white/5 bottom border. The input is full-width up to 576px, fully rounded, 1px white/10 border, panel background, 8px/16px padding, 14px text, and muted placeholder; below sm the header tightens to 8px horizontal padding and 8px gap so the pill and bell fit a 390px viewport. Focus changes the border to Spotify Green with no ring or outline.

### Track Row

A dense, quiet shelf row. The row is a full-width button with 16px gap, 6px radius, 10px/12px padding, and 14px text; activating it plays the track and opens the Song Detail modal. It is transparent by default and goes white/10 on hover. The leading index is 24px wide, 12px, right-aligned, tabular, and muted; the title is white and medium; artist and album are muted, truncated columns revealed at sm and md; the duration is 12px tabular muted on the right. A downloaded track carries a green check SVG after its title **only in PreviewModal** — Library and AlbumView rows do not show the checkmark since they are the local library. AlbumView rows replace the number with a green play SVG on hover and keyboard `focus-visible`, keeping the now-playing note otherwise. There are no dividers. The currently playing row takes a white/5 fill and replaces its index with a green note SVG; the title stays white. Every row ends with a 40px round heart button (SVG, `aria-pressed`): a muted outline when not favorited, a green filled heart when favorited, with a visible focus ring. The heart is a sibling of the row button, so it never starts playback. Home, Liked Songs, AlbumView, and SearchView rows also place a 40px round add-to-playlist button just before the heart: a muted list-plus SVG that moves to white on white/10 hover, with `aria-label="Add <title> to playlist"`, `aria-haspopup="menu"`, and `aria-expanded`. Its menu is a fixed 208px panel (no shadow; panel surface plus white/10 hairline) with playlist rows showing name and tabular count, a "New playlist" row with plus SVG, muted hover fills, and a green focus ring; clicking outside, scrolling, or Escape closes it and Escape returns focus to the trigger.

### Artist & Album Cards

Covers on a dark shelf, soft and roomy. The card is a 12px-radius `#181818` panel with a 1px white/10 hairline and 20px padding in a 2/4/5-column grid with 20px gaps; hover or focus-within brightens the border to white/20. Artist art is a full circle with a hashed gradient placeholder (emerald, fuchsia, sky, amber, rose, or indigo into zinc-900) showing up to two white 30px semibold initials at 85% white when no portrait exists; album art is a square with an 8px radius, using `cover_url` from the album cache (Cover Art Archive) first, then the embedded cover, then a 36px muted note SVG on the gradient fallback. On hover or focus-within the cover wrapper (`card-cover`) lifts 2px and the artwork (`cover-zoom`) scales to 1.02 inside its clipped mask, with 200ms ease-out motion and no ambient card shadow. A 40px green play button (44px on touch) sits bottom-right with a black play SVG and `shadow-lg`; on fine pointers it fades/slides in on card hover or focus, while on touch and when the card is focused it stays visible. Titles clamp to two lines instead of truncating; meta is 12px tabular muted text ("N albums" / "N tracks") with correct pluralization. The card for the currently playing album (and the matching artist card while browsing) gets a 1px accent ring and a green note icon beside its title; no shadow is added.

### Artist Detail

Selecting an artist keeps the section header and adds a 12px-radius `#181818` profile panel with a 1px white/10 hairline and 20px padding. Inside, a 112px circular portrait shows the image or a hashed gradient with up to two white 30px semibold initials; the bio is 14px muted leading-6 text clamped to four lines with a 12px "Mostra tutto"/"Mostra meno" toggle when long (no nested scroll), followed by 12px muted outlined genre chips and clickable similar-artist pills. Without a Last.fm key the bio area reads "Artist bio requires a Last.fm API key." as a single discreet 12px muted line; when a key is configured but no bio exists it reads "No artist bio available.", and fetch failures show "Artist metadata unavailable." in the same quiet helper style. Album cards below use the same panel/hairline/cover-first card system.

### Section Header

A gallery label. The eyebrow is 12px semibold, uppercase, 0.3em tracking, muted; the page title is Space Grotesk 700 at 30px with tight tracking (`mt-3`), while the album title steps up to 36px (`sm`: 48px) with 1.02 leading. Long titles wrap/clamp to two lines. The count pill is full-round with a white/10 border, `px-3 py-1`, and 12px tabular muted text. Headers wrap and align to the bottom edge with 24px (`sm`: 32px) vertical padding and generous spacing between eyebrow, title, and metadata. Home, Liked Songs, Albums, and Playlists pair the title with a primary green **Play** button (40px, play SVG) and a secondary ghost **Shuffle** button (40px, `border-white/10`, toggles `shuffle` state), both dimming to 50% and disabling when the list is empty.

### Album Header

The album view places a back button ("← {artist}") above a cover-first header with 24px (`sm`: 32px) vertical padding. The cover is the protagonist: a 208px square on mobile and 240px from sm up (`h-52 w-52 sm:h-60 sm:w-60`), 8px radius, with no shadow; on hover or focus-within it lifts 2px and zooms 1.02 inside its mask. Cover sources: `cover_url` from the album cache (Cover Art Archive), then embedded file art (`/api/cover`), then a muted note SVG on the gradient fallback. Beside it, the eyebrow reads the release type ("Album", "Single", or "Singles" for the aggregate singles folder) with a 12px tabular year chip; the title is Space Grotesk 36px (`sm`: 48px) clamped to two lines. A 12px tabular muted meta row shows pluralized track count, total duration, release date, and label; normalized genre chips (12px outlined pills) follow below. When no enriched metadata exists the header says "Metadata not enriched yet." in 12px muted text. Primary **Play** (green, play SVG, `bg-accent text-black`) and secondary **Shuffle** (ghost, `border-white/10`, toggles `shuffle` state and plays) sit below the metadata, both 40px with visible focus rings. No "downloaded" indicators appear here — those live only in PreviewModal.

### Liked Songs

The same shelf as Home, filtered to favorites. Home and Liked Songs share the Library header and list layout: an eyebrow ("Your library" / "Your favorites"), a 30px Space Grotesk headline ("All your music" / "Liked Songs"), a pluralized count pill, and primary **Play** / secondary **Shuffle** actions identical to the album header (disabled when empty), plus add-to-playlist and heart on every row. Liked rows carry the heart in its green filled state; un-hearting removes the row immediately (optimistic, restored if the API call fails). The empty state reads "No liked songs yet. Tap the heart on a track." (Home: "No tracks yet. Add an artist from the sidebar.").

### Playlists

Custom playlists reuse the shelf hierarchy without artwork. The PlaylistView header uses a "Playlist" eyebrow and a 30px Space Grotesk title clamped to two lines beside a 40px ghost pencil button (`aria-label="Rename playlist"`) that prompts for a new name, plus a primary green **Play** button, a secondary ghost **Shuffle** button with `aria-pressed="true"` and green text when active, and a full-round pluralized track-count pill; Play and Shuffle disable at 50% on an empty playlist. Below sm a 40px **Edit**/**Done** toggle (`aria-pressed`) reveals per-row reorder and remove controls while the heart stays visible; from sm up those controls are always shown. An empty playlist shows a 1px white/10 bordered panel/60 well with the plain 14px muted sentence "This playlist is empty. Use the add-to-playlist button on any track to build it." Populated rows use 10px vertical padding, 8px inter-control gaps, and columns as AlbumView: index or green note SVG for the current track, white medium title clamped to two lines (with a muted artist line below sm), muted artist/album columns from sm/md, tabular duration, then 40px ghost chevron up/down buttons (44px on touch, dim at list edges, `aria-label="Move <title> up/down"`) and a 40px round close-icon remove button (`aria-label="Remove <title> from playlist"`), followed by the 40px heart last. The currently playing row takes white/5 and `aria-current="true"`; controls are siblings of the row button so they never start playback. No drag-and-drop; reordering is arrow-only and persists through the API.

### Player Bar

The listening console. The footer is a 96px bar (plus 1px white/10 top border) with a 95% panel background and backdrop blur; its inner row is centered at up to 1600px with 16px padding and 24px gaps. The left quarter is a single clickable button block (`aria-label="Open song detail"`) holding 56px cover art (6px radius; `cover_url` → embedded `cover` → emerald-to-zinc gradient fallback with a larger note icon), a 14px medium truncated title, and a 12px muted artist; the cover zooms 1.02 inside its mask on hover or focus-within, and clicking anywhere on the block opens the Song Detail modal for the current track without restarting playback. The center transport uses muted filled SVG icons: 16px shuffle/repeat (green when active, with `aria-pressed`), 20px previous/next, and a 40px white circular play/pause with black 20px SVG that scales to 105% on hover and fades to 40% when disabled. A 16px queue SVG follows repeat; it is muted, turns green while the panel is open, and carries `aria-expanded`. The progress row is up to 576px wide with 12px tabular times and an accent-green range input. The right quarter holds a 20px mute SVG and a 96px accent range, hidden below sm. Every control meets the 40px hit area (44px on touch). Below sm the cover shrinks to 40px and only previous/play/next remain in the transport.

### Queue Panel

A drawer of what plays next, floated above the player. The panel is a 12px-radius panel surface with a white/10 border and no shadow, inset 12px from the top and right edges (12px margins and full width below sm) and ending 16px above the player; it is not modal and has no backdrop. The header pairs a "Queue" eyebrow and a 12px muted track count with a 40px muted close-icon button that gains white/10 on hover. Rows are compact 6px-radius entries with 8px gaps: a 16px right-aligned index column that becomes a green note SVG for the current track, a 14px medium truncated title over a 12px muted "artist · duration" line, and three 40px muted SVG buttons (chevron up, chevron down, close) that brighten on white/10 hover. Move buttons dim at the list edges, and the remove button on the playing track is disabled. The current row takes white/5. The panel closes with Esc or the close button and returns focus to the player's queue toggle.

### Song Detail Modal

A centered modal for the current track. The overlay is fixed, z-50, black/70 with backdrop blur; the panel is `max-w-5xl`, 90vh tall, 16px radius, panel surface, white/10 border, and `shadow-2xl`. A slim header (`px-5 py-3.5 sm:px-6`) pairs a 11px "Song detail" eyebrow with a 40px muted close-icon button (`aria-label="Close song detail"`). Above sm, the body is a 40/60 two-column grid: the left column scrolls independently and leads with the cover as protagonist — a full-width square with 12px radius and no shadow (`cover_url` → embedded `cover` → gradient/note fallback), lifting 2px and zooming 1.02 inside its mask on hover or focus-within. Below it sits the Space Grotesk title at 30px (`sm`: 36px, 1.05 leading), clickable white artist and muted album buttons that close the modal and navigate to ArtistsView/AlbumView, 12px muted type/year/release-date/label chips, 40px heart, add-to-playlist button, and 40px queue button, then Details with track/disc numbers, tabular duration, 12px outlined genre chips, a Credits eyebrow with white names and muted roles, and a ghost "Update metadata" button with refresh SVG that disables and reads "Updating..." only while polling enrichment (auto-triggered for un-enriched tracks; errors red-300; empty state "No extra metadata yet." in 12px muted). An About the artist section follows with a 40px portrait, a 4-line clamped bio (12px muted) expanded by a 12px "Mostra tutto"/"Mostra meno" toggle with no nested scroll, and similar-artist pills. The right column is a dedicated Lyrics panel on a black/20 inset with an uppercase 11px "Lyrics" eyebrow and its own scroll region (capped at 55vh on mobile); synced lines are full-width left-aligned 6px-radius buttons with 8px/14px padding, muted with white/5 hover, while the active line takes white/5 and white semibold with `aria-current="true"`, auto-scrolls into view, and seeks playback on click. Plain lyrics fall back to pre-wrapped muted body text; loading, unavailable ("No lyrics found for this track."), fetch-error, and "Instrumental track — no lyrics." states are plain quiet sentences. Below sm the modal is a full-screen square sheet in a single column (208px cover, info, actions, then lyrics) with no outer radius. Opening moves focus to the close button, traps Tab/Shift+Tab inside the dialog (including its teleported playlist menu), and Escape, the close button, or an outside click closes it and returns focus to the opener. Changing tracks while open reloads detail, cover, and lyrics in place without closing.

### Download Panel

A compact control dock inside the shelf. The panel is a 12px-radius, 1px white/10 border with 16px padding. The header pairs "Add music" at 14px semibold with a 10px uppercase 0.2em-tracked "Jobs" label. The mode switch is a two-column grid with 4px gap inside a 12px-radius black/30 well; the active segment is white/10 on white, inactive is muted and moves to white on hover, and both dim to 40% when disabled. The text input is 6px-radius, white/10 bordered, black/30 filled, 8px/12px padded, 14px, and focuses to Spotify Green. The submit button is full-width, 6px-radius, green with black 14px semibold text, brightens on hover, and dims to 50% when disabled. Job chips are full-round, 12px semibold, with queued/running/done/error colors from the status palette. Searches that queue in the background (202) never lock the form: the input clears and a compact "Search queue" list under the button shows each queued/running target with a muted search SVG or an accent spinner and its status chip, while finished searches surface through the notification bell instead of a blocking loader.

### Notification Bell & Dropdown

The header's quiet alert center. A 40px ghost bell button sits at the right of the search pill, muted and brightening to white on white/10 hover; unread notifications add a full-round accent-green badge at its top-right with 10px black semibold tabular text (capped at `99+`), hidden when there are none. `aria-label="Notifications"`, `aria-haspopup="menu"`, and `aria-expanded` describe it. The dropdown is a right-anchored 320px panel (`max-w-[calc(100vw-2rem)]`, 12px radius, panel surface, white/10 hairline, no shadow) that stays inside a 390px viewport: its header pairs a 12px uppercase 0.2em-tracked muted "Notifiche" eyebrow with an accent "Mark all as read" text action, followed by a `max-h-96` scrollable list. Each row is a full-width button with 12px padding and 12px gap: a 32px white/5 circle holding a muted type icon (search, alert, download), a 14px medium title, a 12px muted body clamped to two lines, an 11px tabular relative timestamp ("adesso", "2 min fa"), and a 2px accent unread dot; unread rows take white/5. The empty state is the centered 14px muted sentence "Nessuna notifica". Clicking a row marks it read, closes the menu, and for `search_done` opens the cached artist preview; Esc, outside click, or the bell's trigger closes it, and Esc returns focus to the bell.

### Notification Toast

A transient echo of new notifications. When the 5-second poll (only while the tab is visible) discovers an unread notification, a fixed `z-40` toast appears bottom-right above the player: a 320px (`max-w-[calc(100vw-2rem)]`) 12px-radius panel with a white/10 hairline and panel surface, no shadow, and `role="status"`. It mirrors the bell row — 32px white/5 icon circle, 14px title, clamped 12px muted body — plus an accent "Apri" text action on `search_done` that marks it read and opens the artist preview, and a 40px muted close-icon button. One toast shows at a time, a newer notification replaces it, and it auto-dismisses after about 8 seconds.

### Preview Modal

A record crate opened over the room. The overlay is fixed, black/75, backdrop-blurred, and centers a 4xl-wide panel capped at 90vh with a 16px radius, white/10 border, panel surface, and shadow-2xl. The header uses 20px padding, a white/10 bottom border, a "Preview" eyebrow, a 24px bold artist name, 14px muted release/track counts, and a 40px muted close-icon button that gains white/10 on hover. The body scrolls; release rows are 8px-radius with a white/5 border and black/20 fill, 16px accent checkboxes, and an expandable track list that highlights white/5 on hover. Downloaded tracks are muted with a green check SVG and disabled selection. The footer has a white/10 top border, a muted selected count, a ghost Cancel button, and a green "Download selected" primary button. Focus moves to the close button on open; Escape and backdrop click close.

### Status & Feedback

Functional color, used briefly. Errors are red-300 on red-500/10; running jobs are amber; done is green; queued is neutral. Empty states are plain 14px muted sentences ("No tracks yet. Add an artist from the sidebar."). Loading is "Loading…" in 14px muted. No illustrations and no skeleton shimmer. Notifications are quiet panels rather than banners: unread state is a white/5 row with a 2px accent dot, and the bell badge and toast "Apri" action are the only green accents.

### Named Rules

**The Hover Reveals Play Rule.** On fine pointers, play controls on cards appear on hover and keyboard focus; on touch (`hover: none`) they stay visible, and card focus-within also reveals them. They are never the only way to open the card.

## Accessibility & Motion

### Named Rules

**The Hit Area Rule.** Interactive controls keep at least a 40px (44px on coarse pointers) hit area without enlarging the glyph. Keep at least 8px between adjacent row actions, especially reorder, remove, and heart controls, so taps do not land on the wrong target.

**The Focus Ring Rule.** Keyboard focus uses a 2px accent outline with 2px offset and never the browser default outline. Inputs keep the accent border focus treatment.

**The Icon Set Rule.** Structural UI icons are inline SVGs from `frontend/src/components/Icon.vue` using solid fill or 1.8px stroke with round caps; sizes are 16, 20, or 24px. Never use Unicode glyphs for structure. The now-playing indicator is the same note SVG everywhere it appears.

**The Reduced Motion Rule.** Under `prefers-reduced-motion: reduce`, disable transforms, animations, smooth scrolling, and nonessential transitions. Card cover lift (2px translate), in-mask cover zoom (1.02), and play-button slide/scale are removed; color, background, border, and opacity transitions remain so state changes still read clearly. Animations run at 0.01ms and lyric auto-scroll uses `behavior: auto` instead of smooth scrolling.

## Do's and Don'ts

### Do:

- **Do** keep #1db954 for playback, download, confirmation, focus, and active toggles; use #1ed760 only for hover.
- **Do** step surfaces through #000000 (sidebar), #121212 (canvas), and #181818 (panel), separated by white/5–white/10 hairlines.
- **Do** use rounded-full for search, chips, and circular play controls; rounded-md for rows, buttons, and inputs; rounded-xl for cards.
- **Do** set metadata in 12px muted gray and keep titles white at medium or semibold weight.
- **Do** use uppercase eyebrows with 0.2–0.3em tracking to label sections.
- **Do** reveal the green play FAB on hover/focus-within on fine pointers and keep it visible on touch, with a visible focus ring.
- **Do** keep card hover motion to a 2px cover lift and 1.02 in-mask zoom with 200ms ease-out timing, and drop transforms under `prefers-reduced-motion`.
- **Do** use tabular numerals for track numbers, durations, counts, and times.
- **Do** let album art carry color; placeholders may use the six named gradients, but chrome stays neutral.
- **Do** highlight the active synced lyric line with a white/5 fill and white semibold text, keeping other lines muted; green stays on actions and focus rings.

### Don't:

- **Don't** introduce a second accent hue; red and amber are status-only.
- **Don't** use green for large backgrounds, decorative fills, or non-action text.
- **Don't** add ambient shadows to cards or panels; express cover lift with a 2px translate and 1.02 in-mask zoom, reserving shadows for hover play buttons and modals.
- **Don't** use glassmorphism beyond the existing backdrop blur on the sticky header, player, and modal backdrop.
- **Don't** use neon glows, glossy gradients, or literal wood/paper textures.
- **Don't** set body copy in uppercase tracked labels or introduce a second typeface.
- **Don't** exceed rounded-2xl or use pill shapes for large cards.
- **Don't** use Tailwind palette colors for brand chrome; red/amber status states and artwork placeholder gradients are the only exceptions.
