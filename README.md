# SkillLink

SkillLink is a freelancing platform where clients post projects and freelancers apply to them with tokens. It includes:

- a **React** frontend (`SkillLink-main/`)
- a **FastAPI** backend with **PostgreSQL + pgvector** (`backend/`)
- real-time **messaging** between a client and a freelancer, tied to each application (WebSocket)
- a local **AI assistant** (Qwen 3.5 4B on Ollama) that answers how-to questions in **English and Arabic**, using a user guide (`docs/kb/`) and retrieval (RAG)
- an **admin** area for users and the knowledge base

Everything runs in Docker. Nothing needs to be installed on the host except Docker.

## Requirements

- Docker Desktop (Windows: with the WSL 2 backend) or Docker Engine with Compose v2
- For the AI assistant on GPU: an NVIDIA GPU with a recent driver (tested on an RTX 5060 Laptop, 8 GB). Docker Desktop passes the GPU through automatically on Windows.
- About 6 GB of disk space for the models (`qwen3.5:4b` ≈ 3.3 GB, `bge-m3` ≈ 1.2 GB)

## Quick start

```powershell
copy .env.example .env      # then edit the secrets (see below)
docker compose up -d --build
```

The first start downloads the two models, which can take several minutes. Then open **http://localhost:8080**.

Check that everything is healthy:

```powershell
docker compose ps
curl http://localhost:8080/api/health
# {"db":"ok","ollama":"ok","models":{"qwen3.5:4b":true,"bge-m3":true},"kb":{"documents":24,"indexed":24}}
```

The API documentation is at http://localhost:8080/api/docs.

## Accounts

| Account | Email | Password |
|---|---|---|
| Admin | `ADMIN_EMAIL` from `.env` | `ADMIN_PASSWORD` from `.env` |
| Demo clients | `ahmed.hassan@demo.skilllink.app`, `sarah.mohamed@…`, `omar.khaled@…`, `laila.mostafa@…` | `Demo12345` |
| Demo freelancers | `mohamed.ahmed@demo.skilllink.app`, `mariam.ali@…`, `youssef.ibrahim@…`, `nour.hassan@…` | `Demo12345` |

Demo data (users, jobs, applications and two conversations) is created once when `SEED_DEMO_DATA=true`. Set it to `false` for a clean installation.

New accounts get 50 tokens. Applying to a job costs 5, 10 or 15 tokens depending on the job's maximum budget (up to $300, up to $800, above $800). The Token Store is a demo: no real payment happens.

## Services

| Service | What it does | Port |
|---|---|---|
| `frontend` | nginx serving the React build; proxies `/api` and `/ws` to the backend | `APP_PORT` (8080) |
| `backend` | FastAPI on uvicorn (one worker, needed for the in-memory WebSocket hub). Runs migrations, creates the admin, seeds demo data and indexes the guide on startup | internal 8000 |
| `db` | PostgreSQL 16 with pgvector | internal |
| `ollama` | Ollama with GPU access | internal |
| `ollama-init` | Pulls `LLM_MODEL` and `EMBED_MODEL`, then exits | – |

Data is stored in the Docker volumes `pgdata` and `ollama`. `docker compose down -v` deletes both (you will need to download the models again).

## Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `APP_PORT` | `8080` | Port of the web app on the host |
| `COOKIE_SECURE` | `false` | Set to `true` when served over HTTPS |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `skilllink` | Database credentials |
| `JWT_SECRET` | – | **Change it.** Long random string used to sign tokens |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | `15` / `7` | Session lifetimes. The access token lives in memory only; the refresh token is an httpOnly cookie, rotated on every use |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | – | First admin account, created on startup if missing |
| `OLLAMA_URL` | `http://ollama:11434` | Where the backend finds Ollama |
| `LLM_MODEL` / `EMBED_MODEL` | `qwen3.5:4b` / `bge-m3` | Models used by the assistant |
| `ASSISTANT_RATE_LIMIT_PER_MINUTE` | `10` | Questions per user per minute |
| `SEED_DEMO_DATA` | `true` | Create the demo accounts and jobs |

Generate a secret, for example: `python -c "import secrets; print(secrets.token_urlsafe(48))"`, or in PowerShell `[Convert]::ToBase64String((1..48 | % { Get-Random -Max 256 }))`.

## The AI assistant

- Logged-in users open it from the chat icon at the bottom right, or from **AI Assistant** in the sidebar.
- It only answers questions about using SkillLink. It searches the guide in the question's language (and in the other language if nothing good is found), refuses politely when nothing relevant is found, and shows the guide sections it used.
- Answers stream token by token (Server-Sent Events). Chats are saved per user and can be deleted.
- It cannot see personal data such as applications or messages.

### Editing the guide

The guide lives in `docs/kb/en/*.md` and `docs/kb/ar/*.md`. Each file starts with front matter:

```markdown
---
slug: messaging
language: en
title: Messaging
---

# Messaging

## Who can message whom?
...
```

- Use the same `slug` for the English and Arabic version of a page.
- `##` and `###` headings split the page into the sections the assistant searches. Keep each section focused on one topic.
- Changed files are re-indexed automatically when the backend starts (`docker compose restart backend`).
- Admins can also upload, edit, delete and re-index pages in **Admin → Knowledge Base**. A page edited there is no longer overwritten by its file.

### Using Ollama installed on Windows instead of the container

If the GPU is not available inside Docker, run Ollama on the host and point the backend at it:

```powershell
ollama pull qwen3.5:4b
ollama pull bge-m3
```

In `.env`, set `OLLAMA_URL=http://host.docker.internal:11434`, then start only the other services:

```powershell
docker compose up -d --build db backend frontend --no-deps
```

## Development

Run the backend tests (they use the separate `skilllink_test` database):

```powershell
docker compose up -d db
docker compose run --rm --no-deps -v "${PWD}/backend:/app" backend python -m pytest -q
```

Evaluate the assistant against the indexed guide (needs the models; writes `backend/tests/rag_eval_report.md`):

```powershell
docker compose run --rm --no-deps -v "${PWD}/backend:/app" backend python -m tests.rag_eval
```

Lint and build the frontend (the frontend Docker build runs both too):

```powershell
docker run --rm -v "${PWD}/SkillLink-main:/app" -w /app node:22-alpine sh -c "npm ci && npm run lint && npm run build"
```

For hot reload, run `npm run dev` in `SkillLink-main/` with Node 22. Vite proxies `/api` and `/ws` to `http://localhost:8000`, so publish the backend port first (add `ports: ["8000:8000"]` to the `backend` service).

Database changes go through Alembic:

```powershell
docker compose run --rm --no-deps -v "${PWD}/backend:/app" backend alembic revision --autogenerate -m "describe the change"
```

## Troubleshooting

| Problem | What to check |
|---|---|
| `ollama-init` keeps running | It is still downloading the models: `docker compose logs -f ollama-init` |
| The assistant answers "temporarily unavailable" | `curl http://localhost:8080/api/health` shows whether Ollama and both models are available |
| Slow answers | Check that the GPU is used: `docker compose exec ollama ollama ps` should show `100% GPU`. If not, update the NVIDIA driver and Docker Desktop, or use the host Ollama fallback above |
| GPU not found when starting `ollama` | On Windows, enable the WSL 2 backend in Docker Desktop. On Linux, install the NVIDIA Container Toolkit |
| Logged out after a restart | Expected if `JWT_SECRET` changed. Sessions without "Remember me" also end when the browser closes |
| Messages not live | The WebSocket goes through nginx at `/ws`; the app reconnects automatically. Make sure only one backend worker runs |
