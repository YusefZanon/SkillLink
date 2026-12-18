# SkillLink: Backend, Messaging, AI Assistant and Containerization Plan

**Status:** Built and tested (manual browser run-throughs remain)
**Rule:** Each step ends with its tests. The next step does not start until every test in the current step passes.

---

## 1. Goals

1. Build a backend for SkillLink with **FastAPI** and **PostgreSQL**.
2. Add **real-time messaging** between clients and freelancers (text only).
3. Add an **AI assistant** in a floating chat icon, for logged-in users only. It answers guidance questions in **Arabic and English**, using RAG over a SkillLink user guide. The model is **Qwen 3.5 4B**, hosted locally.
4. Write that user guide, in both languages.
5. Connect the React app to the backend and add the missing client pages (applicant review, client messages).
6. Add an **admin** role for users and the assistant's documents.
7. Run everything in **Docker**.

**Out of scope:** real payments (buying tokens stays a demo), file attachments in messages, assistant features other than guidance (such as writing proposals).

---

## 2. Architecture

```
Browser (React + Vite build, served by nginx)
   │  /api/*  (REST, JSON, SSE for AI streaming)
   │  /ws     (WebSocket for messaging)
   ▼
FastAPI backend ───────────► PostgreSQL 16 + pgvector
   │                          (app data + guide embeddings)
   ▼
Ollama  (qwen3.5:4b for chat, bge-m3 for embeddings, GPU)
```

| Container | Image | Purpose |
|---|---|---|
| `db` | `pgvector/pgvector:pg16` | App data and document vectors, stored on a named volume |
| `ollama` | `ollama/ollama` (processor, or NVIDIA GPU with `docker-compose.gpu.yml`) | Runs the LLM and the embedding model; pulls both models on first start |
| `backend` | Python 3.12 slim | Runs migrations, then seed data, then indexes the guide, then serves the API with uvicorn |
| `frontend` | Node build stage, then `nginx:alpine` | Serves the React app and forwards `/api` and `/ws` to the backend (same address, so the login cookie works) |

**Fallback:** if GPU access inside Docker does not work, set `OLLAMA_URL=http://host.docker.internal:11434` to use the Ollama already installed on Windows.

---

## 3. Folder structure

```
SkillLink-main/                     ← workspace root
├── PLAN.md
├── docker-compose.yml
├── .env.example
├── SkillLink-main/                 ← React app (stays in place)
│   ├── Dockerfile
│   ├── nginx.conf
│   └── src/ ...
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/        (config, security, dependencies, rate limiting)
│   │   ├── db/          (engine, session, base)
│   │   ├── models/      (SQLAlchemy models)
│   │   ├── schemas/     (Pydantic models)
│   │   ├── api/routes/  (auth, users, jobs, applications, saved, tokens,
│   │   │                 notifications, conversations, ws, assistant, admin)
│   │   └── services/    (tokens, applications, messaging, rag, llm, indexing)
│   ├── seed/
│   └── tests/
└── docs/kb/
    ├── en/*.md
    └── ar/*.md
```

---

## 4. Technology choices

| Area | Choice | Reason |
|---|---|---|
| API | FastAPI, async | Built-in WebSockets, streaming responses and OpenAPI docs |
| Database access | SQLAlchemy 2 (async) + asyncpg | Mature and well typed |
| Migrations | Alembic | Versioned changes to the database schema |
| Validation | Pydantic v2 | Ships with FastAPI |
| Login | JWT access token (15 min) + refresh token in an httpOnly cookie (7 days) | Stateless, and safe against XSS reading the refresh token |
| Passwords | Argon2 | Current recommended password hashing |
| Vector search | pgvector (HNSW, cosine distance) | Same database, so one less service |
| Embeddings | `bge-m3` (1024 dimensions) | Strong for both Arabic and English |
| LLM | `qwen3.5:4b` (set in `.env`), thinking mode off | Fits in 8 GB of GPU memory; fast replies |
| Backend tests | pytest + httpx AsyncClient + a separate test database | Real database, no mocks |

---

## 5. Data model

| Table | Key columns |
|---|---|
| `users` | id (UUID), email (unique), password_hash, full_name, role (`freelancer`/`client`/`admin`), is_active, is_verified, token_balance, token_version (raised to end all logins), created_at |
| `freelancer_profiles` | user_id, title, location, hourly_rate, bio, avatar_initials, profile_completion |
| `client_profiles` | user_id, company_name, location, bio |
| `skills` / `user_skills` | name (unique) / user_id, skill_id |
| `jobs` | id, client_id, title, description, category, work_type (Remote/Hybrid/Onsite), budget_min, budget_max, payment_type, experience_level, tokens_required, status (`pending`/`open`/`in_progress`/`completed`/`closed`/`rejected`), review_note, featured, deadline, created_at |
| `job_skills` | job_id, skill_id |
| `applications` | id, job_id, freelancer_id, cover_letter, status (`under_review`/`shortlisted`/`accepted`/`rejected`/`cancelled`/`withdrawn`), tokens_spent, created_at, updated_at. A freelancer can apply to a job only once |
| `saved_jobs` | user_id, job_id (together unique) |
| `token_transactions` | id, user_id, type (`bonus`/`purchase`/`spent`/`refund`), amount, description, reference_id, created_at |
| `notifications` | id, user_id, title, message, is_read, created_at |
| `activities` | id, user_id, type, title, description, created_at |
| `conversations` | id, application_id (unique), created_at, last_message_at |
| `conversation_participants` | conversation_id, user_id, last_read_at |
| `messages` | id, conversation_id, sender_id, body, created_at |
| `kb_documents` | id, slug, language (`en`/`ar`), title, content_hash, updated_at |
| `kb_chunks` | id, document_id, section_title, content, embedding vector(1024), chunk_index |
| `ai_chat_sessions` / `ai_chat_messages` | user_id, created_at / session_id, role, content, sources (JSON), created_at |

### Business rules
- **Welcome bonus:** 40 tokens on sign-up.
- **Application cost:** 5 tokens for every job.
- **AI assistant cost:** 5 tokens for every answer written by the model. Greetings, refusals and failed answers are free, and administrators do not pay.
- **Approval:** a new job is `pending` until an administrator approves it (`open`) or refuses it with a reason (`rejected`). A new title, description or category needs approval again.
- **Verification:** an administrator can give a user the Verified badge. Unverified users can still post and apply.
- **Applying:** check the balance, subtract the tokens, record the transaction, create the application, and create the notification and activity entries. All of this happens in **one database transaction**, with the user's row locked (`SELECT ... FOR UPDATE`) so two applications at the same time cannot overspend.
- **Withdrawing** while still `under_review` refunds the tokens. A rejection does **not** refund them.
- **Accepting** an application sets the job to `in_progress` and cancels all other waiting applications without a refund. The client can then mark the job `completed`.
- **Messaging:** a conversation belongs to one application. Only that application's freelancer and the job's client can read or send in it. Suspended users cannot send.
- **Demo token purchase:** fixed packages, credited immediately, no payment.

---

## 6. API overview

All routes are under `/api`.

| Group | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/change-password` |
| Profile | `GET/PUT /users/me/profile`, `GET /users/{id}` (public profile) |
| Jobs | `GET /jobs` (search, category, type, sort, page), `GET /jobs/{id}`, `POST /jobs` (client), `PUT /jobs/{id}` (owner), `DELETE /jobs/{id}` (owner), `POST /jobs/{id}/complete` (owner), `GET /jobs/mine` (client) |
| Applications | `POST /jobs/{id}/apply`, `GET /applications/mine` (freelancer), `POST /applications/{id}/withdraw`, `GET /jobs/{id}/applications` (client owner), `PATCH /applications/{id}/status` (client owner) |
| Saved jobs | `GET /saved-jobs`, `POST /saved-jobs/{job_id}`, `DELETE /saved-jobs/{job_id}` |
| Tokens | `GET /tokens/balance`, `GET /tokens/transactions`, `GET /tokens/packages`, `POST /tokens/purchase` (demo) |
| Notifications | `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all` |
| Activities | `GET /activities` |
| Dashboard | `GET /dashboard/freelancer`, `GET /dashboard/client` |
| Conversations | `GET /conversations`, `POST /conversations` (by application_id), `GET /conversations/{id}/messages?before=&limit=`, `POST /conversations/{id}/messages`, `POST /conversations/{id}/read` |
| WebSocket | `GET /ws`. Events sent to the browser: `message.new`, `message.read`, `typing`, `presence`. Events from the browser: `typing`, `read` |
| Assistant | `POST /assistant/chat` (SSE stream), `GET /assistant/sessions`, `GET /assistant/sessions/{id}`, `DELETE /assistant/sessions/{id}` |
| Rules | `GET /rules` (token prices, categories, support address; public) |
| Admin | `GET /admin/stats`, `GET /admin/users`, `PATCH /admin/users/{id}` (suspend/activate, verify), `GET /admin/jobs`, `POST /admin/jobs/{id}/approve`, `POST /admin/jobs/{id}/reject`, `GET/POST/PUT/DELETE /admin/kb/documents`, `POST /admin/kb/reindex` |
| Health | `GET /health` (database + Ollama reachable) |

---

## 7. Execution steps and tests

Every step ends with its **tests**. I run them and report the results before moving on.

### Step 0: Environment setup

**Work**
- Check that Docker Desktop (WSL 2 backend) is installed and running.
- Check that the GPU is visible inside Docker.

**Tests**
- [ ] `docker version` and `docker compose version` work.
- [ ] `docker run --rm --gpus all nvidia/cuda:12.8.0-base-ubuntu22.04 nvidia-smi` shows the RTX 5060. If this fails, use the host-Ollama fallback.

---

### Step 1: Containers and backend skeleton

**Work**
- Write `docker-compose.yml` with the four services, health checks, named volumes and `.env.example`.
- Write the backend Dockerfile, the settings module, the database session, Alembic setup and `GET /api/health`.
- Write the frontend Dockerfile (Node build, then nginx) and the nginx config that forwards `/api` and `/ws`.
- Write a one-off ollama-init step that pulls `qwen3.5:4b` and `bge-m3`.

**Tests**
- [ ] `docker compose up -d --build` finishes, and every service becomes `healthy`.
- [ ] `GET http://localhost:8080/api/health` returns `{"db":"ok","ollama":"ok"}`.
- [ ] `http://localhost:8080` serves the current React app.
- [ ] `docker compose exec ollama ollama list` shows both models.
- [ ] `docker compose exec db psql ... -c "CREATE EXTENSION IF NOT EXISTS vector"` succeeds.

---

### Step 2: Database models and migrations

**Work**
- Write all models from section 5 and the first Alembic migration.
- Write the seed script: 1 admin (from `.env`), 3 clients, 4 freelancers, about 10 jobs based on the current mock data, some applications, and a few conversations.

**Tests**
- [ ] `alembic upgrade head` runs cleanly on an empty database, and `alembic downgrade base` followed by `upgrade head` also works.
- [ ] Every expected table exists (checked with `\dt`).
- [ ] Running the seed script twice creates no duplicates.
- [ ] pytest: the database rules are enforced (one application per job and freelancer, unique email, unique saved job).

---

### Step 3: Login and users

**Work**
- Register, log in, refresh, log out, `me` and change password.
- Role checks, rejection of suspended users, and profile get/update for freelancers and clients.

**Tests (pytest)**
- [ ] Registering as a freelancer gives 40 tokens and a `bonus` transaction.
- [ ] A duplicate email returns 409. A weak password or bad email returns 422.
- [ ] Login with the correct password gives an access token and a refresh cookie. A wrong password returns 401.
- [ ] Refresh returns a new access token, and the old refresh token stops working. After logout, refresh returns 401.
- [ ] A suspended user cannot log in, and their existing token is rejected.
- [ ] A freelancer calling a client-only route gets 403.
- [ ] Change password works only with the correct current password.

---

### Step 4: Jobs, applications, saved jobs, tokens, notifications

**Work**
- All endpoints for these groups from section 6, plus the dashboard summary endpoints.

**Tests (pytest)**
- [ ] A client can create, edit and delete their own job. Another client gets 403 on it.
- [ ] Job filters (search, category, type, sort) and paging return the right results.
- [ ] `tokens_required` follows the budget-tier rule.
- [ ] Applying subtracts the tokens and creates the application, the transaction, a notification for the client and an activity entry.
- [ ] Applying with too few tokens returns 402, and nothing changes.
- [ ] Applying twice to the same job returns 409.
- [ ] **Concurrency:** 5 applications fired at once with enough tokens for only 2 leave exactly 2 applications and a balance that never goes below 0.
- [ ] Withdrawing while under review refunds the tokens. Withdrawing after shortlisting is refused.
- [ ] Status changes are allowed only in the defined order. Accepting sets the job to `in_progress`, and each change notifies the freelancer.
- [ ] Saving and unsaving a job is idempotent.
- [ ] A demo purchase adds tokens and records a `purchase` transaction.
- [ ] Marking one notification or all notifications as read updates the unread count.

---

### Step 5: Messaging

**Work**
- Conversation REST endpoints, a WebSocket connection manager (logs in with the access token), and the `message.new`, `message.read`, `typing` and `presence` events. Messages are saved before they are broadcast.

**Tests**
- [ ] pytest: only the application's freelancer and the job's client can create or read the conversation. Anyone else gets 403.
- [ ] pytest: messages page correctly with `before` and `limit`, and unread counts are right before and after `read`.
- [ ] pytest (WebSocket test client): user A sends a message and user B receives `message.new` live. The message is also stored in the database.
- [ ] pytest: a WebSocket without a token, or with an invalid one, is closed with code 4401.
- [ ] pytest: a suspended user cannot send messages.
- [ ] Manual: two browser windows (client and freelancer) exchange messages in real time. Typing indicator, read receipts and online dot all work.

---

### Step 6: User guide (English and Arabic)

**Work**
- Write 12 guide sections in `docs/kb/en/` and the matching Arabic files in `docs/kb/ar/`:
  1. Getting started
  2. Accounts and roles
  3. Freelancer profile
  4. Finding jobs
  5. Applying and tokens
  6. Saved jobs and tracking applications
  7. Posting jobs (clients)
  8. Reviewing applicants (clients)
  9. Messaging
  10. Notifications and settings
  11. Rules, safety and acceptable use
  12. FAQ and troubleshooting
- Each file has front matter (`slug`, `title`, `language`) and short headed sections.

**Tests**
- [ ] A script checks that every English file has an Arabic file with the same `slug`, and that front matter is valid.
- [ ] A script checks that the guide's numbers match the backend rules (welcome bonus, token prices, refund rules, application statuses) by reading them from the backend config.
- [ ] Manual review: the Arabic text reads naturally and is not a word-for-word translation.

---

### Step 7: AI assistant (RAG)

**Work**
- **Indexing:**
  1. Split each file at its `##` and `###` headings, aiming for roughly 200–500 tokens per chunk.
  2. Embed each chunk with bge-m3 and store it in `kb_chunks` with an HNSW index.
  3. On startup, re-index only files whose content has changed.
- **Answering:**
  1. Detect the question's language from the share of Arabic characters.
  2. Search the top 5 chunks in that language. If the best match is weak, also search the other language.
  3. If the best match is still below the relevance threshold, refuse politely and point to support.
  4. Otherwise build the prompt: a system prompt in the user's language (guidance only, use only the given sections, answer in the user's language), the last 6 turns of the conversation, and the retrieved sections.
  5. Call Ollama with `think: false`, low temperature, and streaming on.
  6. Stream the reply to the browser with SSE, then send a final `sources` event.
- **Storage and limits:** sessions and messages are saved. Each user is limited to 10 requests per minute.

**Tests**
- [ ] pytest: chunking respects headings and size limits, and re-indexing an unchanged file does nothing.
- [ ] pytest: language detection on 10 English, 10 Arabic and 5 mixed samples.
- [ ] **Search test set:** 30 questions (15 English, 15 Arabic) with the expected guide section. Target: the right section appears in the top 5 results for at least 90% of them. Results are recorded in `backend/tests/rag_eval_report.md`.
- [ ] Off-topic questions (for example "write me a poem" or "what's the weather") are refused in the same language they were asked in.
- [ ] Not logged in returns 401. Going over the rate limit returns 429.
- [ ] The first word of a streamed answer appears in under 3 seconds on the RTX 5060. The measured times are recorded.
- [ ] Manual: 5 English and 5 Arabic questions. Answers are correct, in the right language, and show their sources.

---

### Step 8: Frontend connected to the backend

**Work**
- `api.js`: send the access token, retry once after refreshing on a 401, handle errors, and parse SSE streams.
- `AuthContext`: real login and sign-up, protected routes by role, redirect to the right dashboard.
- `StoreContext`: load from the API, keeping its current function names. Remove `mockData.js` and the hard-coded arrays in pages.
- Freelancer pages: Dashboard, Jobs, Saved Jobs, Applications (with withdraw), Tokens, Profile and Settings (profile and password) all use real data.
- **Messages:** real conversations over the WebSocket, shared by both roles.
- **Client pages:**
  - The Client Dashboard uses real data for posting, editing, deleting and completing jobs.
  - **Applicant review (new page):** lists a job's applicants with their profiles, with Shortlist, Accept, Reject and Message actions.
  - **Client Messages (new route).**
  - The client sidebar gets links to the new pages.
- **AI chat:**
  - A floating chat widget on every logged-in page.
  - Answers stream in as they are written, with clickable sources.
  - `dir="auto"` so Arabic displays right-to-left.
  - "New chat" and history.
  - The `/ai-assistant` page uses the same backend, and its quick actions become example guide questions.

**Tests**
- [ ] `npm run lint` and `npm run build` pass inside the frontend container build.
- [ ] Manual freelancer run-through: sign up, check the 40 tokens, browse and filter jobs, save one, apply, see the balance drop and the application listed, withdraw, see the refund, buy demo tokens, edit the profile, change the password, log out and log back in.
- [ ] Manual client run-through: sign up, post a job, see the applicant (from the freelancer run-through), shortlist, message, accept, mark completed.
- [ ] Messaging works both ways in two browsers.
- [ ] AI widget: English and Arabic questions stream correctly and show right-to-left when needed. Logged-out users never see the widget.
- [ ] Refreshing on any page keeps the user logged in. An expired access token refreshes silently.
- [ ] No console errors on any page.

---

### Step 9: Admin

**Work**
- Backend admin endpoints (section 6) and an admin layout with three pages:
  - **Overview:** counts of users, jobs, applications and messages.
  - **Users:** search, suspend and reactivate.
  - **Knowledge base:** list documents, upload or replace a `.md` file in English or Arabic, delete, re-index.

**Tests**
- [ ] pytest: every `/admin/*` route returns 403 for freelancers and clients.
- [ ] pytest: a suspended user's next request returns 401, and their WebSocket is closed.
- [ ] pytest: uploading a changed document re-indexes only that document, and the assistant then finds the new content.
- [ ] Manual: log in as admin, suspend a freelancer and confirm they are logged out; edit a guide section and confirm the assistant's answer changes.

---

### Step 10: Final check and documentation

**Work**
- Update `README.md`: prerequisites, `docker compose up`, default accounts, environment variables, how to add guide documents, troubleshooting (GPU, host-Ollama fallback).
- Final pass over error handling and security settings (CORS, cookie flags, limits on request size and message length).

**Tests**
- [ ] Full rebuild from scratch: `docker compose down -v`, then `docker compose up -d --build`. Everything comes up healthy with seed data and the guide indexed, with no manual steps.
- [ ] The full pytest suite passes inside the backend container.
- [ ] The run-throughs from Step 8 and Step 9 are repeated on the fresh stack.

---

## 8. Progress tracker

| Step | Description | Status | Tests |
|---|---|---|---|
| 0 | Environment setup | Done | Passed: Docker 29.1, Compose v5, RTX 5060 visible in a CUDA container |
| 1 | Containers and backend skeleton | Done | Passed: all services healthy, `/api/health` → db ok, ollama ok, both models present; `qwen3.5:4b` tag exists |
| 2 | Database models and migrations | Done | Passed: migrate up/down/up, idempotent seed, 6 constraint tests |
| 3 | Login and users | Done | Passed: 10 pytest |
| 4 | Jobs, applications, tokens, notifications | Done | Passed: 14 pytest (incl. concurrent applying) |
| 5 | Messaging | Done | Passed: 5 pytest (REST + WebSocket); two-browser live messaging confirmed by the user |
| 6 | User guide (English and Arabic) | Done | Passed: 35 pytest (completeness, numbers match config, chunking) |
| 7 | AI assistant (RAG) | Done | Passed: 11 pytest (401, 429, refusal, greeting, sessions); retrieval 30/30 in top 5 (100%); 4/4 off-topic refused; warm first token median 0.44s, max 2.13s — see `backend/tests/rag_eval_report.md`; English and Arabic answers confirmed in the browser by the user |
| 8 | Frontend connected to the backend | Done (browser run-throughs by the user) | Passed: lint + build in the Docker build; 20/20 end-to-end API checks through nginx (`tests/smoke_stack.py`) incl. WebSocket + SSE |
| 9 | Admin | Done | Passed: 11 pytest (403/401, suspension ends sessions + WebSocket, KB re-index); admin login + stats through nginx |
| 10 | Final check and documentation | Done | README written; security pass (token redacted from logs, nginx headers); clean database install → migrate, seed, index in ~40s, smoke 20/20 |

---

## 9. Risks

| Risk | Mitigation |
|---|---|
| The RTX 5060 is not visible inside Docker | Point the backend at the Ollama already installed on Windows (one `.env` change) |
| The exact `qwen3.5:4b` tag is not on Ollama | The model name is set in `.env`; check the tag in Step 1 and use the closest official Qwen 3.5 4B build |
| A 4B model gives weaker Arabic answers | Guide written natively in Arabic, strict "use only these sections" prompt, low temperature, refusal below the relevance threshold |
| The GPU is busy when several users ask at once | Per-user rate limit; Ollama queues requests |
| WebSocket connections are kept in one process's memory | Run a single uvicorn worker (enough for this project). Postgres LISTEN/NOTIFY can be added later if it ever needs more |
