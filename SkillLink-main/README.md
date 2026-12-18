# SkillLink frontend

The React app for SkillLink, built with Vite. The backend is in `../backend`, and the main README explains how to run everything together.

## Work on the UI

1. Start the backend with its development port: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build` (in the main folder).
2. In this folder, run `npm ci` once, then `npm run dev`. Node 22 is needed.

`npm run lint` and `npm run build` must pass before a change is merged.

## Where things are

| Folder | What it holds |
|---|---|
| `src/pages` | One folder per page |
| `src/components` | Shared parts: layout, job dialogs, AI assistant |
| `src/context` | Login, live updates and the user's data |
| `src/services/api.js` | All requests to the backend, including login renewal |
| `src/services/rules.js` | Token prices and categories, read from the backend |

Set `VITE_API_URL` only when the API is hosted at another address (see `CORS_ORIGINS` in `.env.example`).
