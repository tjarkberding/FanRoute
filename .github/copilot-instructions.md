<!-- Purpose: repository-specific guidance for AI coding assistants. Keep concise. -->
# FanRoute — Copilot / AI assistant instructions

This file contains concise, actionable guidance for AI coding agents working in this repository.

1) Project overview
- **Type**: Full-stack web application — Django backend (`fanroute_backend`) + React frontend (planned).
- **Purpose**: Help football fans plan away trips by scanning for potential encounters with other fan groups. The app retrieves same-day football matches and train connections to identify overlapping routes with rival/other fan bases.
- **Backend**: Django 5.2.7 project with three apps: `transport`, `football`, `encounters`.
- **Frontend**: React (to be developed) — will consume Django APIs.
- **Data & storage**: uses SQLite at `fanroute_backend/db.sqlite3` (configured in `core/settings.py`).
- **Package manager**: `uv` (lockfile at `fanroute_backend/uv.lock`).

2) Architecture & key files
- **Django project root**: `fanroute_backend/` with `manage.py` and `pyproject.toml` (dependencies declared there).
- **Settings & URLs**: `core/settings.py`, `core/urls.py`. DEBUG=True, ALLOWED_HOSTS=["*"]. All three apps in `INSTALLED_APPS`.
- **App structure**: each app has `models.py`, `views.py`, `admin.py`, `migrations/` and a `services/` directory.

### `transport` app
- **Models**: `Station` (name, ibnr), `Journey` (origin, destination, departure_time, arrival_time), `Leg` (journey FK, origin, destination, times, train_type, train_number, sequence).
- **Services**:
  - `railway.py` → `RailwayService`: fetches journeys from `https://v6.db.transport.rest`. Key methods: `get_journeys(start, destination, ...)`, `get_and_save_journeys(...)` (persists via mapper), private `__lookup_station_ids`.
  - `mapper.py` → `JourneyMapper`: maps raw API JSON to `Journey`/`Leg`/`Station` ORM objects.
- **Tests**: `transport/tests/test_railway_service.py` — calls `get_journeys("Stuttgart", "Munich")` live (no mocks yet).

### `football` app
- **Models**: `Team` (name, hometown), `Match` (external_id, home_team FK, away_team FK, kickoff).
- **Services**:
  - `matches.py` → `FootballService`: fetches fixtures from OpenLigaDB (`https://api.openligadb.de/`). Key method: `get_league_matches(match_date, league)` — filters by date and returns list of dicts.
  - `mapper.py` → `MatchMapper`: maps OpenLigaDB response dicts to `Match`/`Team` ORM objects. Contains a hardcoded `team_to_city` lookup for Bundesliga clubs.
- **Ad-hoc script**: `football/services/service_test` (no `.py` extension) — quick local runner, not a proper test module.
- **Tests**: `football/tests.py` — currently empty.

### `encounters` app
- **Models**: `Encounter` (leg_a FK → `transport.Leg`, leg_b FK → `transport.Leg`, unique together; enforces different journeys and normalises leg order by PK in `clean()`), `AwayTrip` (team, origin, destination, M2M to `transport.Journey`).
- **Services**:
  - `route_matcher.py` → `find_away_route_for_match(match_id)` — stub/incomplete; loads a match and looks up journeys. Not yet functional.
- **Tests**: `encounters/tests.py` — currently empty.

3) Developer workflows (how to run & test)
- Activate the project venv (`.venv` inside `fanroute_backend`):
  - PowerShell: `& .\fanroute_backend\.venv\Scripts\Activate.ps1`
- Run the Django dev server:
  - `cd fanroute_backend` then `python manage.py runserver`
- Run tests (scoped):
  - All tests: `cd fanroute_backend` then `python manage.py test`
  - Single app: `python manage.py test transport`
  - Single file: `python manage.py test transport.tests.test_railway_service`
- Run tests from workspace root (PowerShell, one-liner):
  ```powershell
  & .\fanroute_backend\.venv\Scripts\Activate.ps1; cd .\fanroute_backend; python manage.py test
  ```

4) Project-specific conventions & patterns
- **Service layer**: external-integration and business logic lives in `<app>/services/` as plain Python classes. Instantiate in views/tests; avoid heavy Django coupling inside services.
- **Mapper pattern**: a separate `mapper.py` class translates API JSON → Django ORM objects (see `JourneyMapper`, `MatchMapper`). Follow this pattern for new data sources.
- **Domain concepts**:
  - **Away trip** (`AwayTrip`): a fan group's journey from their hometown to an away match; links to one or more `Journey` objects.
  - **Encounter** (`Encounter`): two `Leg`s (from different `Journey`s) that share the same train segment, indicating fans from two groups are on the same train.
  - **Match data**: fetched from OpenLigaDB via `FootballService`, persisted via `MatchMapper`.
- **Tests call external APIs**: `test_railway_service.py` makes live HTTP requests. Mock `requests.get` when adding new tests to avoid CI depending on network.
- **`requests` usage**: `transport` and `football` services use `requests` directly. It is not listed as an explicit dependency in `pyproject.toml` (only a transitive dep via other packages) — consider adding it explicitly.

5) Integration points & external dependencies
- **Transport API**: `https://v6.db.transport.rest` (Deutsche Bahn REST) — used by `RailwayService`.
- **Football API**: `https://api.openligadb.de/` (OpenLigaDB) — used by `FootballService`.
- **Declared dependencies** (`pyproject.toml`): Django >= 5.2.7, pyhafas >= 0.6.1, python-dotenv >= 1.2.1, certifi >= 2025.10.5. Python >= 3.12.
- **Environment**: `load_dotenv()` called in `core/settings.py`. No `.env` currently in the repo; secret key is hardcoded in settings (DEBUG=True, not production-ready).

6) Guidance for code changes and PRs
- When adding tests for `RailwayService` or `FootballService`, mock `requests.get` to avoid live network calls.
- Keep `<app>/services/` pure-Python; dependency-inject HTTP clients where possible for easier mocking.
- For new data sources, follow the `RailwayService` + `JourneyMapper` split: one class for HTTP fetching, one for ORM mapping.
- Encounter detection logic belongs in `encounters/services/`, not in views.
- Complete `encounters/services/route_matcher.py` before wiring up encounter detection endpoints.
- For small changes, run `python manage.py test` locally before opening a PR.

7) Useful examples (copyable)
- Use `RailwayService`:
  ```py
  from transport.services.railway import RailwayService
  svc = RailwayService()
  journeys = svc.get_journeys("Stuttgart", "München", results=3)
  ```
- Use `FootballService`:
  ```py
  from datetime import date
  from football.services.matches import FootballService
  svc = FootballService()
  matches = svc.get_league_matches(date(2026, 2, 27), "bl1")
  ```
- Mock `requests.get` in a test:
  ```py
  from unittest.mock import patch, MagicMock
  with patch("transport.services.railway.requests.get") as mock_get:
      mock_get.return_value = MagicMock(json=lambda: {"journeys": []})
      mock_get.return_value.raise_for_status = lambda: None
      journeys = svc.get_journeys("A", "B")
  ```

8) Open tasks / known gaps
- `encounters/services/route_matcher.py` is incomplete — the journey lookup logic is missing.
- `football/services/mapper.py` has a hardcoded `team_to_city` dict for Bundesliga clubs; other leagues/teams will map to `"Unknown"`.
- No API endpoints (views/URLs) are wired up yet beyond the Django admin.
- `requests` should be added as an explicit dependency in `pyproject.toml`.
- Tests for `football` and `transport` apps have been fully implemented.
- Tests include mocked unit tests, database coverage, and optional integration tests for real-world scenarios.
- `football/services/service_test` (no `.py` ext) is a quick local runner, not integrated into the test suite.

If anything here is unclear or you want more detail, tell me which area to expand.
