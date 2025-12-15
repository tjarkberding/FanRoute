<!-- Purpose: repository-specific guidance for AI coding assistants. Keep concise. -->
# FanRoute — Copilot / AI assistant instructions

This file contains concise, actionable guidance for AI coding agents working in this repository.

1) Project overview
- **Type**: Full-stack web application — Django backend (`fanroute_backend`) + React frontend (planned).
- **Purpose**: Help football fans plan away trips by scanning for potential encounters with other fan groups. The app retrieves same-day football matches and train connections to identify overlapping routes with rival/other fan bases.
- **Backend**: Django 5.x project with single app `transport` (code under `fanroute_backend/transport`).
- **Frontend**: React (to be developed) — will consume Django APIs.
- **Data & storage**: uses SQLite at `fanroute_backend/db.sqlite3` (configured in `core/settings.py`).

2) Architecture & key files
- **Django project root**: `fanroute_backend/` with `manage.py` and `pyproject.toml` (dependencies declared there).
- **Settings & URLs**: `core/settings.py`, `core/urls.py` (minimal, DEBUG=True, `transport` included in `INSTALLED_APPS`).
- **App structure**: `transport/models.py`, `transport/views.py`, `transport/admin.py` and a `services/` directory for non-Django-business logic.
- **Service examples**: 
  - `transport/services/railway.py` defines `RailwayService` — uses direct HTTP calls to `https://v6.db.transport.rest` for train connections.
  - Future services will fetch football match data (leagues, fixtures, stadiums).
- **Ad-hoc script**: `transport/services/railway_test` exists as a quick script showing how the service is used (note: this file has no `.py` extension in the repo listing).
- **Tests**: unit/integration tests live in `transport/tests/` (example: `test_railway_service.py` uses `django.test.TestCase` and instantiates `RailwayService`).

3) Developer workflows (how to run & test)
- Activate the project venv (the workspace uses a `.venv` inside `fanroute_backend`):
  - PowerShell: `& .\fanroute_backend\.venv\Scripts\Activate.ps1`
- Run the Django dev server:
  - `cd fanroute_backend` then `python manage.py runserver`
- Run tests (scoped):
  - All tests: `cd fanroute_backend` then `python manage.py test`
  - Single app: `python manage.py test transport`
- Quick service script: there is a small runner `transport/services/railway_test` but it may not be a proper module — prefer running examples from a short helper or using `python -c` with proper imports.

4) Project-specific conventions & patterns
- **Service layer**: long-running or external-integration logic is placed in `transport/services/` as plain Python classes (e.g., `RailwayService`). Prefer instantiating these classes in views/tests rather than adding heavy Django coupling.
- **Domain concepts**: 
  - **Away trip**: user's journey from origin to away match stadium
  - **Encounter detection**: identify when fans from different matches use same train connections (same time, same route)
  - **Match data**: retrieve fixtures for a given date from football APIs (to be implemented)
- **Tests call external APIs**: `test_railway_service.py` calls `RailwayService.print_kleinbottwarer()` which makes live HTTP requests. Tests in CI should mock network calls — treat these as integration-style by default.
- **No models yet**: `transport/models.py` is empty. Models will be added for matches, trips, fan groups, etc.
- **Dependency host**: external network calls use `requests` — tests and local runs will require network access unless mocked.

5) Integration points & external dependencies
- **Transport APIs**: 
  - `https://v6.db.transport.rest` (Deutsche Bahn REST API) — all train connection queries go through this API
- **Football data APIs** (to be integrated):
  - Potential sources: OpenLigaDB, football-data.org, or similar for German leagues
- Declared dependencies: see `fanroute_backend/pyproject.toml` (Django, requests, python-dotenv, certifi). Python >= 3.12.
- Environment: project uses `python-dotenv` (`load_dotenv()` is called in `core/settings.py`) — check for a `.env` (none found during scan). Secret key is currently in settings and DEBUG=True.

6) Guidance for code changes and PRs
- When adding tests that touch `RailwayService`, avoid making live network calls — mock `requests.get` where appropriate.
- Keep `transport/services/` pure-Python and dependency-inject clients where convenient (makes mocking easier in tests).
- For football match services, follow same pattern as `RailwayService` — separate class in `transport/services/`.
- When implementing encounter detection logic, prefer service-layer business logic over view-layer.
- For small changes, run `python manage.py test transport` locally before opening a PR.

7) Useful examples (copyable)
- Instantiate service in a test or script:
  ```py
  from transport.services.railway import RailwayService
  svc = RailwayService()
  svc.print_connection()
  ```
- Run tests from workspace root (PowerShell):
  ```powershell
  & .\fanroute_backend\.venv\Scripts\Activate.ps1; cd .\fanroute_backend; python manage.py test transport
  ```

8) What I couldn't infer (ask the maintainer)
- Is `transport/services/railway_test` expected to be runnable as-is? It lacks a `.py` extension in the repo listing.
- Any preferred environment variables or a canonical `.env` to include for local development?
- Which football data API should be used for match retrieval?
- Should encounter detection consider only direct rivals or all fan groups?

If anything here is unclear or you want more detail (examples of mocking `requests` in tests, adding football match service, or implementing encounter detection logic), tell me which area to expand.
