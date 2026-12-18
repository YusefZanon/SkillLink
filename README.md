# SkillLink

SkillLink is a freelancing platform where clients post projects and freelancers apply to them with tokens. It includes:

- a **React** frontend (`SkillLink-main/`)
- a **FastAPI** backend with **PostgreSQL + pgvector** (`backend/`)
- real-time **messaging** between a client and a freelancer, tied to each application (WebSocket)
- a local **AI assistant** (Qwen 3.5 4B on Ollama) that answers how-to questions in **English and Arabic**, using a user guide (`docs/kb/`) and retrieval (RAG)
- an **admin** area to approve projects, verify users and manage the knowledge base

Everything runs in Docker. Nothing needs to be installed on the host except Docker.

## Requirements

- Docker Desktop (Windows: with the WSL 2 backend) or Docker Engine with Compose v2
- About 8 GB of free memory for the AI assistant. The rest of the site works without it
- Optional: an NVIDIA GPU with a recent driver, which makes the assistant much faster (tested on an RTX 5060 Laptop, 8 GB)
- About 6 GB of disk space for the models (`qwen3.5:4b` ≈ 3.3 GB, `bge-m3` ≈ 1.2 GB)

## Quick start

```powershell
copy .env.example .env      # then fill in the three empty values (see below)
docker compose up -d --build
```

`POSTGRES_PASSWORD`, `JWT_SECRET` and `ADMIN_PASSWORD` start empty, and the app refuses to start until they are set. Generate each one with:

```powershell
docker run --rm python:3.12-slim python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open **http://localhost:8080**. The site starts right away. The first start also downloads the two AI models, which can take several minutes; until then only the assistant is unavailable.

With an NVIDIA GPU, start it like this instead (and use the same two `-f` options in later `docker compose up` commands):

```powershell
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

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

Demo data (users, jobs, applications and two conversations) is created once when `SEED_DEMO_DATA=true`. It is off by default because the demo password is public: turn it on only on your own computer. Turning it off later does not remove accounts that already exist.

## Platform rules

- New freelancers and clients get **40 tokens**.
- Applying to a job costs **5 tokens**. An answer written by the AI assistant also costs **5 tokens**; greetings, refusals and failed answers are free, and administrators never pay.
- Posting a project is free, but an administrator must **approve** it (**Admin → Project Approval**) before freelancers see it. Changing its title, description or category later needs approval again.
- **Accepting** one applicant cancels all other waiting applicants. Like a rejection, this does not refund tokens. Tokens are refunded when a freelancer withdraws an application that is still under review, and when the project is closed or not approved.
- Administrators can give users a **Verified** badge (**Admin → Users**). Unverified users can still post and apply.
- The Token Store is a demo: no real payment happens.

The numbers are set in one place, `backend/app/core/config.py` (`welcome_bonus`, `application_token_cost`, `assistant_token_cost`). The UI reads them from the backend; after changing them, also update the guide in `docs/kb/`.

## Services

| Service | What it does | Port |
|---|---|---|
| `frontend` | nginx serving the React build; proxies `/api` and `/ws` to the backend | `APP_PORT` (8080) |
| `backend` | FastAPI on uvicorn (one worker, needed for the in-memory WebSocket hub). Runs migrations, creates the admin, seeds demo data and indexes the guide on startup | internal 8000 |
| `db` | PostgreSQL 16 with pgvector | internal |
| `ollama` | Runs the AI models, on the processor or on the GPU (`docker-compose.gpu.yml`) | internal |
| `ollama-init` | Pulls `LLM_MODEL` and `EMBED_MODEL`, then exits | – |
| `tests` | Runs the backend tests. Only starts when you ask for it | – |

Data is stored in the Docker volumes `pgdata` and `ollama`. `docker compose down -v` deletes both (you will need to download the models again).

## Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `APP_PORT` | `8080` | Port of the web app on the host |
| `COOKIE_SECURE` | `false` | Set to `true` when served over HTTPS |
| `CORS_ORIGINS` / `COOKIE_SAMESITE` | – / `lax` | Only when the UI is hosted at another address than the API: the UI's address, and `none` (which also needs `COOKIE_SECURE=true`). Build the UI with `VITE_API_URL` set to the API's address |
| `SUPPORT_EMAIL` | `support@skilllink.example` | Shown in the app. The default is a placeholder: set a real address |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `skilllink` / – / `skilllink` | Database credentials. The password is **required** |
| `JWT_SECRET` | – | **Required**, at least 32 characters. Signs the login tokens |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | `15` / `7` | Session lifetimes. The access token lives in memory only; the refresh token is an httpOnly cookie, rotated on every use |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | `admin@skilllink.app` / – | First admin account, created on startup if missing. The password is **required**. Later changes are made in the app under **Settings → Security** |
| `OLLAMA_URL` | `http://ollama:11434` | Where the backend finds Ollama |
| `LLM_MODEL` / `EMBED_MODEL` | `qwen3.5:4b` / `bge-m3` | Models used by the assistant |
| `OLLAMA_VERSION` | `latest` | Ollama version. Set a fixed one to keep every installation the same |
| `ASSISTANT_RATE_LIMIT_PER_MINUTE` | `10` | Questions per user per minute |
| `SEED_DEMO_DATA` | `false` | Create the demo accounts and jobs |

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

If you already use Ollama on Windows, or the GPU is not available inside Docker, run Ollama on the host and point the backend at it:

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
docker compose run --rm --build tests
```

The test database is created together with the main one. If the tests report that it does not exist, create it once: `docker compose exec db createdb -U skilllink skilllink_test`, then `docker compose exec db psql -U skilllink -d skilllink_test -c "CREATE EXTENSION vector"`.

The run-through in a real browser is described in `e2e/README.md`. On GitHub, all checks run automatically on every push (`.github/workflows/checks.yml`).

Evaluate the assistant against the indexed guide (needs the models; writes `backend/tests/rag_eval_report.md`):

```powershell
docker compose run --rm --no-deps -v "${PWD}/backend:/app" backend python -m tests.rag_eval
```

Lint and build the frontend (the frontend Docker build runs both too):

```powershell
docker run --rm -v "${PWD}/SkillLink-main:/app" -w /app node:22-alpine sh -c "npm ci && npm run lint && npm run build"
```

For hot reload, start the backend with its development port, then run `npm ci` and `npm run dev` in `SkillLink-main/` with Node 22. Vite proxies `/api` and `/ws` to that port, which only your own computer can reach:

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

Database changes go through Alembic:

```powershell
docker compose run --rm --no-deps -v "${PWD}/backend:/app" backend alembic revision --autogenerate -m "describe the change"
```

### Keeping versions the same

`backend/constraints.txt` fixes the versions of the two largest backend packages; the others have an allowed range. After the tests pass, you can fix all of them to exactly what you tested:

```powershell
docker compose run --rm --no-deps -T backend pip freeze > versions.txt
```

Check the list, save it as `backend/constraints.txt` in UTF-8, and rebuild.

## Troubleshooting

| Problem | What to check |
|---|---|
| `ollama-init` keeps running | It is still downloading the models: `docker compose logs -f ollama-init` |
| The assistant answers "temporarily unavailable" | `curl http://localhost:8080/api/health` shows whether Ollama and both models are available |
| Slow answers | Check that the GPU is used: `docker compose exec ollama ollama ps` should show `100% GPU`. If not, start with `docker-compose.gpu.yml` (see Quick start), update the NVIDIA driver and Docker Desktop, or use the host Ollama fallback above |
| GPU not found when starting `ollama` | Start without `docker-compose.gpu.yml` to run on the processor. To use the GPU on Windows, enable the WSL 2 backend in Docker Desktop. On Linux, install the NVIDIA Container Toolkit |
| "Unsafe settings, refusing to start" | `JWT_SECRET` or `ADMIN_PASSWORD` in `.env` is empty, too short or a published value. The message names the one to fix |
| `password authentication failed` after changing `POSTGRES_PASSWORD` | PostgreSQL keeps the password it was created with. Run `docker compose up -d db`, then `docker compose exec db psql -U skilllink -d skilllink` and `\password`, and enter the new one |
| "Too many login attempts" | After 5 wrong passwords the account must wait 15 minutes. Restarting the backend also clears it: `docker compose restart backend` |
| A new project does not appear for freelancers | It waits for approval: log in as the administrator and open **Project Approval** |
| Logged out after a restart | Expected if `JWT_SECRET` changed. Sessions without "Remember me" also end when the browser closes |
| Messages not live | The WebSocket goes through nginx at `/ws`; the app reconnects automatically. Make sure only one backend worker runs |
