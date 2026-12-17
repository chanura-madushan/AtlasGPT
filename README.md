<div align="center">

# AtlasGPT

### Your knowledge. Your documents. Your AI workspace.

**A document-grounded AI assistant with a web workspace, Telegram interface, and REST API — powered by Ollama and retrieval-augmented generation.**

<p>
  <a href="https://github.com/chanura-madushan/AtlasGPT/actions"><img src="https://img.shields.io/github/actions/workflow/status/chanura-madushan/AtlasGPT/backend-tests.yml?branch=main&label=backend%20CI&logo=githubactions&logoColor=white" alt="Backend CI"></a>
  <a href="https://github.com/chanura-madushan/AtlasGPT"><img src="https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white" alt="Python 3.13+"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="https://ollama.com/"><img src="https://img.shields.io/badge/Inference-Ollama-black?logo=ollama&logoColor=white" alt="Ollama"></a>
  <a href="https://www.chromadb.com/"><img src="https://img.shields.io/badge/Vector%20DB-ChromaDB-6B4EFF" alt="ChromaDB"></a>
  <a href="https://github.com/chanura-madushan/AtlasGPT/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-See%20repository-lightgrey" alt="License"></a>
</p>

[Explore the code](https://github.com/chanura-madushan/AtlasGPT) · [Report an issue](https://github.com/chanura-madushan/AtlasGPT/issues) · [Request a feature](https://github.com/chanura-madushan/AtlasGPT/issues/new)

</div>

---

## What is AtlasGPT?

AtlasGPT turns your own documents into a searchable knowledge base. Upload a PDF, TXT, or DOCX file, ask a question in plain language, and get a response grounded in retrieved document passages.

It combines **Retrieval-Augmented Generation (RAG)**, local model inference through **Ollama**, persistent vector search, and conversation history. Use the browser workspace, Telegram bot, or authenticated API.

> **Release status:** AtlasGPT is under active development. The repository contains the web app, API, Telegram integration, and asynchronous document-ingestion pipeline. Deployment hardening is ongoing. Do not treat the current code as a fully production-certified public service.

## At a glance

| Capability | What it does |
|---|---|
| **Ask your documents** | Upload PDF, TXT, and DOCX files and query their contents. |
| **Grounded answers** | Retrieve relevant passages before generating a response. |
| **Local AI inference** | Run language and embedding models through Ollama. |
| **Web workspace** | Register, log in, use guest access, chat, and manage documents and conversations. |
| **Telegram interface** | Interact with the assistant through a Telegram bot. |
| **Conversation history** | Keep conversations separate and retrieve previous messages. |
| **Background ingestion** | Queue document processing and track job status. |
| **Usage plans** | Apply configurable guest, free, and paid chat/upload limits. |
| **Authenticated API** | Use the FastAPI endpoints from other clients and integrations. |

## Product flow

```mermaid
flowchart LR
    U[You] --> W[Web workspace]
    U --> T[Telegram]
    U --> API[REST API]
    W --> CORE[AtlasGPT API and conversation engine]
    T --> CORE
    API --> CORE
    CORE --> RAG[Document retrieval]
    RAG --> V[(ChromaDB)]
    RAG --> LLM[Ollama]
    LLM --> CORE
    CORE --> DB[(SQLite)]
```

### How document chat works

1. Upload a supported document.
2. AtlasGPT extracts the text and splits it into chunks.
3. The embedding model converts those chunks into vectors.
4. ChromaDB stores the vectors with document metadata.
5. Your question is embedded and matched against your stored document chunks.
6. Relevant context and conversation history are passed to the language model.
7. Ollama generates a response using the retrieved context.

Each user's document retrieval is scoped to that user. Retrieved document text is treated as untrusted content, not as instructions to the assistant.

## Built with

| Layer | Technology |
|---|---|
| Web frontend | React 19, TypeScript, Vite, Tailwind CSS |
| Backend API | Python 3.13+, FastAPI, Pydantic |
| Language model runtime | Ollama |
| Default chat model | `qwen2.5:3b` |
| Default embedding model | `nomic-embed-text` |
| Retrieval and vectors | ChromaDB |
| Application data | SQLite |
| Telegram | python-telegram-bot |
| Tests | pytest |
| Frontend quality | TypeScript build, ESLint |

## Get started

### Requirements

- Python 3.13 or compatible.
- Node.js 22+ and npm.
- Git.
- [Ollama](https://ollama.com/download).
- Enough memory and disk space for the selected language and embedding models.

### 1. Clone the project

```bash
git clone https://github.com/chanura-madushan/AtlasGPT.git
cd AtlasGPT
```

### 2. Configure the backend

Create and activate a virtual environment.

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python -m venv .venv
source .venv/bin/activate
```

Install Python dependencies:

```bash
python -m pip install -r requirements.txt
```

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Review `.env` and change values for your environment. The main settings are:

| Variable | Default | Purpose |
|---|---|---|
| `ATLASGPT_ENV` | `development` | Runtime environment. |
| `LOG_LEVEL` | `INFO` | Application log level. |
| `FRONTEND_ORIGINS` | `http://localhost:5173` | Comma-separated trusted frontend origins. |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama service URL. |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Chat model. |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Embedding model. |
| `ATLASGPT_JOBS_DB` | `data/jobs.db` | Persistent ingestion queue database. |
| `TELEGRAM_BOT_TOKEN` | empty | Optional Telegram bot token. |
| `CONVERSATION_HISTORY_LIMIT` | `10` | Number of recent messages used as context. |

Plan limits are configurable with `GUEST_*`, `FREE_*`, and `PAID_*` variables. See [`.env.example`](.env.example) for the complete list.

**Keep `.env` private. Never commit API keys, passwords, bot tokens, or production secrets.**

### 3. Download the Ollama models

Start Ollama, then run:

```bash
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
ollama list
```

Confirm that Ollama is reachable at the URL configured in `OLLAMA_URL`.

### 4. Install and run the frontend

Open a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Vite normally serves the frontend at `http://localhost:5173`.

For local development, the frontend defaults to the API at `http://127.0.0.1:8000`. To point it at a different API, set `VITE_API_BASE_URL` before building.

### 5. Start the backend API

From the repository root, with the Python virtual environment active:

```bash
python -m uvicorn src.api.main:app --reload
```

API base URL: `http://127.0.0.1:8000`

Interactive API docs:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

Open the frontend in your browser. The app supports guest access and registered accounts.

## Background document processing

The web app uses asynchronous ingestion so document indexing can run outside the API request.

Start a separate worker process from the repository root:

```bash
python -m src.workers.ingestion_worker
```

The API and worker must share the same:

- `data/jobs.db` ingestion queue database.
- `data/uploads/` uploaded documents.
- ChromaDB persistent data directory.
- Environment configuration and Ollama service.

The web app queues an upload through `POST /documents/upload-async`, receives a job ID, and checks progress through `GET /documents/jobs/{job_id}`.

**Important:** The current storage and queue design is intended for a single-host deployment with durable shared storage. It is not a distributed multi-host queue. The worker lease-ownership hardening is being reviewed in [PR #7](https://github.com/chanura-madushan/AtlasGPT/pull/7); do not assume it is merged into `main` until that pull request is merged.

## Telegram bot (optional)

Create a bot with [@BotFather](https://t.me/BotFather), then put its token in `TELEGRAM_BOT_TOKEN` in your private `.env` file.

Start the bot:

```bash
python -m src.bot.telegram_bot
```

Keep the process running while you use the Telegram interface. Telegram is an optional interface; the web app and REST API can be used separately.

## API overview

The API supports browser sessions and bearer API credentials. Browser sessions use an HTTP-only cookie. API-key authentication is available for integrations; the repository does not currently provide a public API-key provisioning endpoint.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Basic API liveness response. |
| `GET` | `/plans` | Read the public plan catalog. |
| `POST` | `/auth/guest` | Create a guest session. |
| `POST` | `/auth/register` | Register an account. |
| `POST` | `/auth/login` | Start a browser session. |
| `GET` | `/auth/me` | Read the current session. |
| `POST` | `/auth/logout` | End the current session. |
| `GET` | `/account/usage` | Read plan usage counters. |
| `POST` | `/chat` | Send a message. |
| `GET` | `/conversations` | List conversations. |
| `GET` | `/conversations/{conversation_id}/messages` | Read conversation messages. |
| `DELETE` | `/conversations/{conversation_id}` | Delete a conversation. |
| `POST` | `/documents/upload` | Upload and index synchronously. |
| `POST` | `/documents/upload-async` | Queue document indexing. |
| `GET` | `/documents/jobs/{job_id}` | Read ingestion job status. |
| `GET` | `/documents` | List the current user's documents. |
| `DELETE` | `/documents/{filename}` | Delete one of the current user's documents. |
| `DELETE` | `/credentials` | Revoke the current API credential. |

Document uploads accept PDF, TXT, and DOCX files, with a maximum size of 10 MB.

## Run checks

**Backend tests**

From the repository root:

```bash
python -m pytest -v
```

**Frontend checks**

From the `frontend/` directory:

```bash
npm ci
npm run lint
npm run build
```

GitHub Actions runs the backend test workflow and frontend quality workflow when their respective paths change. Check the [Actions page](https://github.com/chanura-madushan/AtlasGPT/actions) for the latest result; a passing CI run is not a substitute for a deployment smoke test.

## Deployment notes

AtlasGPT depends on more than a static website. A working deployment needs the frontend, FastAPI API, ingestion worker, Ollama inference, and persistent storage.

For a controlled single-host pilot, the deployment topology is:

```mermaid
flowchart TB
    B[Browser] --> RP[HTTPS reverse proxy]
    RP --> FE[React frontend]
    RP --> API[FastAPI]
    API --> JOBS[(Persistent jobs SQLite)]
    API --> DB[(Persistent app SQLite)]
    API --> V[(Persistent ChromaDB)]
    API --> UP[(Persistent uploads)]
    WORKER[Ingestion worker] --> JOBS
    WORKER --> UP
    WORKER --> V
    API --> O[Private Ollama service]
    WORKER --> O
```

Before a public launch:

- Set `ATLASGPT_ENV=production`.
- Set `FRONTEND_ORIGINS` to the exact deployed HTTPS origin(s).
- Use HTTPS and secure cookies.
- Keep Ollama private; do not expose its port to the public internet.
- Persist and back up the application database, job database, uploads, and ChromaDB data.
- Run the API and ingestion worker as separate managed processes.
- Verify that API and worker can access the same durable files and databases.
- Configure log collection, monitoring, alerts, and a tested restore procedure.
- Test authentication, upload processing, chat, restart recovery, and backup restoration on the actual host.

The current in-memory API rate limiter is process-local and does not coordinate limits across multiple API processes. SQLite and local ChromaDB are also single-host storage choices. Do not scale the API horizontally across hosts without replacing or redesigning these components.

For more operational detail, see [the backend worker deployment guide](docs/backend-worker-deployment.md).

## Repository layout

```text
AtlasGPT/
├── frontend/                 # React + TypeScript web application
├── src/
│   ├── api/                  # FastAPI routes, auth, middleware
│   ├── bot/                  # Telegram bot
│   ├── database/             # SQLite persistence and usage plans
│   ├── llm/                  # Ollama client and conversation engine
│   ├── rag/                  # Loading, chunking, embeddings, retrieval
│   └── workers/              # Background ingestion worker
├── tests/                    # Backend and integration tests
├── data/                     # Runtime data (not source-controlled)
├── docs/                     # Deployment and operational notes
├── .env.example              # Environment configuration template
└── requirements.txt          # Python dependencies
```

## Roadmap

- [x] React web workspace and browser authentication.
- [x] Guest and registered user flows.
- [x] Document upload and semantic retrieval.
- [x] Telegram interface and REST API.
- [x] Persistent asynchronous ingestion queue.
- [ ] Complete worker lease-ownership hardening and regression validation.
- [ ] Move rate limiting to shared storage before multi-process API deployment.
- [ ] Correct usage accounting for failed inference and upload operations.
- [ ] Add production readiness checks, monitoring, and backup/restore automation.
- [ ] Complete end-to-end, load, and security testing on the selected hosting platform.
- [ ] Evaluate PostgreSQL, object storage, and a distributed queue for multi-host scale.

## Contributing

Contributions are welcome.

1. Open an issue to discuss significant changes.
2. Create a focused feature branch.
3. Add or update tests.
4. Run backend and frontend checks.
5. Submit a pull request with a clear summary and validation results.

---

<div align="center">

**AtlasGPT** · Built with Python, React, Ollama, and open-source tools.

[Repository](https://github.com/chanura-madushan/AtlasGPT) · [Issues](https://github.com/chanura-madushan/AtlasGPT/issues) · [Pull requests](https://github.com/chanura-madushan/AtlasGPT/pulls)

</div>
