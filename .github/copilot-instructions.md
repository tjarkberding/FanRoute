<!-- Purpose: repository-specific guidance for AI coding assistants. Keep concise. -->
# FanRoute — Copilot / AI assistant instructions

This file contains concise, actionable guidance for AI coding agents working in this repository.

1) Project overview
- **Type**: Full-stack web application — Django backend (`fanroute_backend`) + React frontend (`frontend`).
- **Purpose**: Help football fans plan away trips by scanning for potential encounters with other fan groups on the same trains.
- **Backend**: Django 5.2.7 + Django REST Framework, four apps: `transport`, `football`, `encounters`, `api`.
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS. Consumes the REST API.
- **Data & storage**: SQLite at `fanroute_backend/db.sqlite3` (configured in `core/settings.py`).
- **Package managers**: `uv` (backend, `fanroute_backend/uv.lock`), `npm` (frontend, `frontend/package-lock.json`).

2) Architecture & key files
- **Django project root**: `fanroute_backend/` with `manage.py` and `pyproject.toml` (dependencies declared there).
- **Settings & URLs**: `core/settings.py`, `core/urls.py` (`/admin/`, `/api/`).
- **App structure**: business logic lives in `<app>/services/`, tests in `<app>/tests/`.

### `transport` app
- **Models**: `Station`, `Journey`, `Leg` (`Leg.matches(other)` compares Legs), `JourneySearch`, `Trip` (`trip_type` AWAY or USER; AWAY requires a `match`).
- **Services**:
  - `railway.py` → `RailwayService`: fetches from Transitous (`https://api.transitous.org/api`). Methods: `get_journeys`, `get_and_save_journeys`, `get_or_fetch_journeys` (cached answer first, `mode` arrival/departure, `force_refresh`).
  - `mapper.py` → `JourneyMapper`: maps API JSON to ORM objects.

### `football` app
- **Models**: `Team` (name, hometown), `Match` (external_id, home_team, away_team, kickoff).
- **Services**:
  - `matches.py` → `FootballService.get_league_matches(match_date, league)`: fetches from OpenLigaDB.
  - `mapper.py` → `MatchMapper`: maps to ORM objects; hardcoded `team_to_city` lookup.

### `encounters` app
- **Services**:
  - `route_matcher.py` → `find_away_routes_for_match(match_id)`: creates or updates the AWAY `Trip` for a match with journeys arriving up to 3 hours before kickoff.
  - `encounter_finder.py` → `find_encounters_for_trip(trip_id)`: calculates read-only shared stretches and coverage with other AWAY trips on the same travel date.
- **Management commands**: `create_test_data [--clean]`, `find_encounters --trip_id <id>`.

### `api` app
- `GET /api/journeys/search/` — params `origin`, `destination`, `datetime` (required), `mode`, `window_hours`, `refresh`.
- `/api/trips/` and `/api/trips/{id}/` — CRUD for USER trips only (AWAY trips are not exposed).
- `GET /api/trips/{id}/encounters/` — finds encounters for a trip.

### `frontend`
- `src/App.tsx`, `src/components/`, `src/api/client.ts`, `src/types/`.
- Vite proxies `/api` to `http://127.0.0.1:8000`, so run the Django server alongside it.
- UI texts are in German.

3) Developer workflows (how to run & test)
- Activate the venv (PowerShell): `& .\fanroute_backend\.venv\Scripts\Activate.ps1`
- Backend (in `fanroute_backend/`):
  - Dev server: `python manage.py runserver`
  - All tests: `python manage.py test`
  - Single app: `python manage.py test transport`
  - Single file: `python manage.py test transport.tests.test_railway_service`
- Frontend (in `frontend/`): `npm ci`, `npm run dev`, `npm run lint`, `npm run build`.
- `frontend/e2e-smoke.mjs` is a Playwright smoke test: `npm run smoke` (in `frontend/`) starts Vite and runs it. It needs the Django server running with `create_test_data` loaded, or `SMOKE_MOCKS=1` for mocked API responses.
- CI (`.github/workflows/ci.yml`) runs backend tests, `makemigrations --check`, frontend lint and build, both smoke modes, and `scripts/check_glossary.py`.

4) Project-specific conventions & patterns
- When implementing an issue, follow `.agents/skills/implement/SKILL.md`.
- **Service layer**: external-integration and business logic lives in `<app>/services/` as plain Python classes or functions; keep it out of views.
- **Mapper pattern**: one class for HTTP fetching, a separate `mapper.py` class for ORM mapping. Follow this for new data sources.
- **Tests**: mock `requests.get` to avoid live network calls. Live Transitous tests run only with `FANROUTE_LIVE_TESTS=1`; other live API tests are marked `@skip`.

5) Integration points & external dependencies
- **Transport API**: Transitous, `https://api.transitous.org/api` — used by `RailwayService`. Non-commercial use only; keep the User-Agent and attribution (see `AGENTS.md` section 5).
- **Football API**: `https://api.openligadb.de/` — used by `FootballService`.
- **Environment**: `load_dotenv()` in `core/settings.py`; `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` come from the environment (see `fanroute_backend/.env.example`). Defaults are dev-only.

6) Useful example: mocking `requests.get`
```py
from unittest.mock import patch, MagicMock

with patch("transport.services.railway.requests.get") as mock_get:
    mock_get.return_value = MagicMock(json=lambda: [])
```

7) Open tasks / known gaps
- `team_to_city` in `football/services/mapper.py` covers Bundesliga clubs only; other teams map to `"Unknown"`.
- No authentication — the APIs are publicly accessible.
- No user FK on `Trip` yet.
- Not production-ready (SQLite, dev defaults).
