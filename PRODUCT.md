# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The project owner plus a few friends and family, each running the app themselves on a local machine or over a trusted LAN. Their job: turn an artist they care about into a complete, correctly tagged local MP3 library, then listen to it without leaving the app.

## Product Purpose

yt-music-downloader builds a local music library from the open web. Given an artist name or a YouTube URL, it walks the artist's MusicBrainz discography, downloads the matching audio, tags it with real metadata and cover art, and serves the resulting files in a Spotify-style local web player. Success is a complete catalog acquired with minimal clicks, files that stay useful outside the app, and playback that needs no other software.

## Positioning

Discography-level automation rather than single-video downloading: one artist name triggers the full MusicBrainz release-group catalog, duplicate-aware selection (album tracks vs. singles), metadata tagging, and a built-in player over the same local files. A YouTube downloader or a streaming service cannot truthfully offer the combination of whole-artist collection, local ownership, and in-app playback.

## Operating Context

Run from two terminals: FastAPI backend on 127.0.0.1:8000 and Vite frontend on 127.0.0.1:5173, or expose the backend on the LAN for trusted devices. Downloads run in a background worker while the user keeps browsing; the library refreshes when a job finishes. External services: MusicBrainz (throttled to about one request per second), ytmusicapi search, yt-dlp downloads, Cover Art Archive. Files land in `<library>/<Artist>/<Album>/<Track>.mp3` (default `downloads/` from source, `~/Music/LinkThatArtist` packaged), and SQLite (`library.db`) caches artist lookups and download state.

## Capabilities and Constraints

- Search by artist name or YouTube URL; preview releases and tracks without downloading; select whole albums or individual tracks.
- Album tracks download by album; single-only tracks go to a `Singles` folder and skip anything already on an album. EPs are skipped, as are recordings under 60 seconds and titles matching skip keywords (interlude, skit, intro, outro, remix, album, remastered).
- Output is 320 kbps MP3 with ID3v2.3 tags (title, artist, album artist, album, track/disc totals, year) and embedded front cover art. Source audio is lossy, so MP3 is the output ceiling; lossless is not a goal.
- Existing files are skipped; untagged existing MP3s are tagged when a run matches them.
- The player supports queueing, shuffle/repeat, volume and mute persistence, keyboard shortcuts, dynamic page title, and OS media controls.
- Single-process backend: download jobs live in memory and run sequentially; a restart drops queued/running jobs.
- No accounts or authentication; keep it to trusted networks. CORS defaults to the Vite dev/preview origins.
- Packaging is not set up; running from source is the supported daily form (open decision: packaged desktop app).
- Future phases are tracked in PLANNED-UPDATES.md (update daemon, prefetch queue, playlists, listening history, dynamic home).

## Brand Commitments

The name yt-music-downloader. The established visual identity is a Spotify-style dark theme (per README); its exact palette and typography belong to the design system, not this file. The product voice is plain and functional.

## Evidence on Hand

A real library in `downloads/` (the user's MP3s — do not delete), a populated `library.db` cache, and repo docs: README.md (usage), AGENTS.md (architecture and gotchas), PLANNED-UPDATES.md (roadmap). No marketing copy, testimonials, pricing, benchmarks, or brand assets beyond the app itself; do not fabricate them.

## Product Principles

1. Whole-library automation over one-off downloads: an artist name should produce the complete catalog with minimal clicks.
2. Local ownership: every track is a tagged MP3 that works outside the app; the player is a convenience, not a lock-in.
3. Correct metadata is part of the product: wrong or missing tags are a failure even when the audio downloaded.
4. Stay a trusted, personal tool: simplicity beats accounts, roles, and multi-user infrastructure.
5. Downloader first, player close behind: browsing and playback should feel effortless, but library building is the job to nail.
