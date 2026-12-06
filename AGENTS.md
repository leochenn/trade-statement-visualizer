# Repository Guidelines

## Project Structure & Module Organization

Local trade statement visualizer with a FastAPI backend and React frontend.

- `backend/app/`: API routes, settings, SQLAlchemy models, schemas, quote adapters, and services.
- `backend/tests/`: pytest coverage for APIs, imports, quotes, migrations, and parsing.
- `backend/alembic/`: database migration configuration and versions.
- `frontend/src/`: React TypeScript app, API client, shared types, and UI components.
- `frontend/e2e/`: Playwright tests and fixtures.
- `scripts/` and `docs/`: utilities, planning notes, and handoff material.
- `backend/data/`, build outputs, caches, and real statement data are ignored and must stay out of commits.

## Build, Test, and Development Commands

Use PowerShell on Windows. Prefer `npm.cmd` to avoid `npm.ps1` policy issues.

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
uv run pytest
uv run alembic upgrade head
```

```powershell
cd frontend
$env:npm_config_cache = "$((Resolve-Path ..).Path)\.npm-cache"
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1 --port 5173
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
```

Root helpers `start-backend.bat`, `start-frontend.bat`, and `stop-backend.bat` cover local workflows.

## Coding Style & Naming Conventions

Python uses 4-space indentation, type hints, and small service-focused modules. Keep routes in `backend/app/api/`, contracts in `schemas/`, and business logic in `services/`.

Frontend code uses TypeScript, React hooks, 2-space indentation, single quotes, and no semicolons. Components use `PascalCase.tsx`; shared types belong in `frontend/src/types.ts`; API calls belong in `frontend/src/api/client.ts`. Run ESLint before submitting frontend changes.

## Testing Guidelines

Backend tests use pytest and are named `test_*.py` under `backend/tests/`. Add focused tests for changed parsing, imports, quote caching, and API behavior.

Frontend e2e tests use Playwright under `frontend/e2e/` with mock API fixtures. Update fixtures when UI flows or response shapes change. Run backend pytest plus frontend lint, build, and e2e checks before opening a PR.

## Commit & Pull Request Guidelines

Recent history follows Conventional Commits, for example `feat: improve kline interactions`, `fix: keep kline marker clicks working during pan`, and `docs: add session handoff`. Use concise imperative subjects with prefixes such as `feat:`, `fix:`, `test:`, `docs:`, or `chore:`.

Pull requests should include a summary, linked issue or context, commands run, and screenshots for UI changes. Note migrations, data privacy, or quote-source impact explicitly.

## Security & Configuration Tips

Trade statements and SQLite databases are local-only. Do not commit `backend/data/`, generated caches, real broker exports, or personal trading data. Agents should respond in Chinese when collaborating in this repository.
