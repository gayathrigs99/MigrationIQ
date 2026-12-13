# MigrationIQ

MigrationIQ is an AI-assisted Oracle-to-PostgreSQL migration API. It combines deterministic SQL analysis and validation with retrieval-grounded Gemini conversion. A LangGraph workflow coordinates the steps and retries conversion when validation finds fixable errors.

## How a migration works

```text
Oracle SQL
   ↓
Analyze Oracle-specific constructs
   ↓
Retrieve matching guidance from ChromaDB
   ↓
Ask Gemini for a structured PostgreSQL conversion
   ↓
Validate the result ── errors and retries left ──→ convert again
   ↓ otherwise
Return SQL, validation findings, references, and review warnings
```

The validator checks for leftover Oracle constructs, parses regular SQL with SQLGlot, and performs structural checks for PL/pgSQL routines. Passing these checks does not prove behavioral equivalence; generated routines still need execution and domain-level tests against PostgreSQL.

## Run locally

Use Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set real values in `.env`:

- `GEMINI_API_KEY`: Gemini API credential.
- `LLM_MODEL`: model name supported by the installed Gemini SDK.

Start the API from the repository root:

```powershell
python -m uvicorn main:app --app-dir app --reload
```

The health check is available at `GET /health`. Interactive API docs are at `/docs`.

## API examples

Convert SQL:

```http
POST /v1/db/migration
Content-Type: application/json

{"sql": "SELECT NVL(status, 'unknown') FROM orders"}
```

Other routes:

- `GET /v1/knowledge/status` reports the indexed chunk count and ChromaDB path.
- `POST /v1/knowledge/ingest` reads Markdown files from the configured knowledge directory and indexes them.
- `GET /v1/knowledge/search?query=Oracle%20NVL&limit=5` searches indexed guidance.

To index the bundled guides before using retrieval, run `python app/ingest.py` from the repository root.

## Security and deployment notes

- `.env`, local ChromaDB data, and Python environments are excluded by `.gitignore`. Use `.env.example` as a template; never commit real credentials.
- Rotate any credential that was ever pushed to a public repository. Removing it in a later commit does not invalidate it or erase it from Git history.
- This local showcase does not implement authentication or rate limiting. Add them before exposing a hosted instance; use proper user/client identity and centralized rate limiting for a multi-worker deployment.
- Do not submit credentials or sensitive production SQL unless your data-handling policy permits sending it to the configured model provider.

## Architecture

- `app/routes`: FastAPI HTTP endpoints and request/response handling.
- `app/agent/graph.py`: LangGraph graph assembly and synchronous invocation.
- `app/agent/nodes.py`: analyze, retrieve, convert, validate, retry routing, and report nodes.
- `app/services/sql_analyzer.py`: deterministic Oracle construct detection.
- `app/services/rag_service.py`: document ingestion and similarity retrieval from ChromaDB.
- `app/services/llm_service.py`: Gemini structured-output integration.
- `app/services/validation_service.py`: deterministic checks on generated PostgreSQL.
- `app/core/container.py`: creates and wires service objects.
- `knowledge_base`: Markdown migration guidance indexed by the RAG service.
- `tests`: unit tests for the analyzer, chunking, converter prompt, workflow, and validation.

## Current limitations

- The workflow uses synchronous calls, including LangGraph `invoke()` and the Gemini client. FastAPI dispatches synchronous routes to its worker thread pool.
- Validation is static. It does not execute SQL against Oracle or PostgreSQL and cannot guarantee equivalent behavior.
- The local showcase has no authentication or rate limiting. A publicly hosted service should add per-client identity, authorization, and centralized rate limiting.
