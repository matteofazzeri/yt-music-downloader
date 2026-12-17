# yt-music-downloader frontend

Vue 3 SPA built with Vite and Tailwind CSS v4. The Spotify-style dark theme tokens live in `src/style.css` under `@theme`.

```sh
npm install
npm run dev
```

The dev server runs on port 5173 and proxies `/api` to the FastAPI backend at `http://127.0.0.1:8000`. Start the backend first with `python api/server.py` from the repo root.

```sh
npm run build    # writes dist/
npm run preview  # serves the build on port 4173
```

Components live in `src/components/`: `Library.vue`, `Player.vue`, and `DownloadForm.vue`, composed in `App.vue`.
