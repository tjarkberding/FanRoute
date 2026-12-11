# FanRoute — Agent Instructions

This file provides operational guidance for AI coding agents working in this repository.

---

## 1. Project Overview

- **Type**: Full-stack web application — Django backend (`fanroute_backend`) + React frontend (`frontend`).
- **Purpose**: Help football fans plan away trips by scanning for potential encounters with other fan groups.
- **Backend**: Django 5.2.7 with four apps: `transport`, `football`, `encounters`, `api`.
- **API**: Django REST Framework provides RESTful endpoints for journey search and trip management.
- **Frontend**: React — consumes Django REST APIs.
- **Database**: SQLite at `fanroute_backend/db.sqlite3`.
- **Package Manager**: `uv` (lockfile at `fanroute_backend/uv.lock`).

---

## 2. Build / Lint / Test Commands

### Activate Virtual Environment
```powershell
& .\fanroute_backend\.venv\Scripts\Activate.ps1
```

### Run Django Dev Server
```powershell
cd fanroute_backend
python manage.py runserver
```

### Run All Tests
```powershell
cd fanroute_backend
python manage.py test
```

### Run Tests for Specific App
```powershell
python manage.py test transport
python manage.py test football
python manage.py test encounters
python manage.py test api
```

### Run Single Test File
```powershell
python manage.py test transport.tests.test_railway_service
```

### Run Tests from Root (PowerShell One-Liner)
```powershell
& .\fanroute_backend\.venv\Scripts\Activate.ps1; cd .\fanroute_backend; python manage.py test
```

### Frontend
```powershell
cd frontend
npm ci
npm run lint
npm run build
npm run smoke                       # starts Vite; needs Django running with create_test_data loaded
$env:SMOKE_MOCKS="1"; npm run smoke # mocked API, no backend needed
```

### Glossary check
```powershell
python scripts/check_glossary.py    # fails on terms GLOSSARY.md says to avoid; CI runs it too
```

### Migrations
```powershell
python manage.py makemigrations
python manage.py migrate
```

### Management Commands

#### Create Test Data
```bash
python manage.py create_test_data          # Creates test data (idempotent)
python manage.py create_test_data --clean  # Deletes and recreates test data
```

#### Find Encounters
```bash
python manage.py find_encounters --trip_id <id>
```

---

## 3. Code Style Guidelines

### General Principles
- Keep services in `<app>/services/` as plain Python classes — avoid heavy Django coupling inside services.
- Follow the **Service + Mapper pattern**: one class for HTTP fetching, one for ORM mapping.
- Place external-integration and business logic in `<app>/services/`.
- Domain logic belongs in `encounters/services/`, not in views.

### Naming Conventions
- **Models**: `PascalCase` (e.g., `Station`, `Journey`, `Trip`).
- **Services/Classes**: `PascalCase` (e.g., `RailwayService`, `JourneyMapper`).
- **Methods/functions**: `snake_case` (e.g., `get_journeys`, `find_away_route_for_match`).
- **Constants**: `UPPER_SNAKE_CASE`.
- **Private methods**: prefix with `_` (e.g., `__lookup_station_ids`).

### Imports
- Standard library first, then third-party, then local.
- Use absolute imports from the project root (e.g., `from transport.services.railway import RailwayService`).
- Example:
  ```python
  from datetime import date
  from unittest.mock import patch, MagicMock

  from django.test import TestCase

  from transport.services.railway import RailwayService
  ```

### Types
- Use type hints for function parameters and return values where beneficial.
- Prefer explicit types in public APIs:
  ```python
  def get_journeys(self, start: str, destination: str, results: int = 3) -> list[dict]:
  ```

### Error Handling
- Use `raise_for_status()` on HTTP responses to catch request failures.
- Let exceptions propagate from services; handle in views/commands.
- For external APIs, catch specific exceptions and log meaningfully.

### Formatting
- Follow PEP 8 (4 spaces indentation).
- Maximum line length: 100 characters (soft limit).
- Use blank lines sparingly to separate logical sections within functions.

### Tests
- Place tests in `<app>/tests/` directory.
- Test file naming: `test_<module_name>.py`.
- Use Django's `TestCase` for model/view tests.
- **Mock `requests.get`** in tests to avoid live network calls:
  ```python
  from unittest.mock import patch, MagicMock

  with patch("transport.services.railway.requests.get") as mock_get:
      mock_get.return_value = MagicMock(json=lambda: [])
      mock_get.return_value.raise_for_status = lambda: None
      journeys = svc.get_journeys("A", "B")  # no station found, so no journeys
  ```
- Live tests call Transitous and are skipped unless `FANROUTE_LIVE_TESTS=1` is set.
  Run them sparingly: `$env:FANROUTE_LIVE_TESTS="1"; python manage.py test transport.tests.test_integration`
- Run tests locally before opening a PR.

---

## 4. Architecture & Key Files

### Django Project Root
`fanroute_backend/` — contains `manage.py` and `pyproject.toml`.

### Settings & URLs
- `core/settings.py` — DEBUG, SECRET_KEY, ALLOWED_HOSTS read from environment (dev defaults)
- `core/urls.py`

### App Structure
Each app has: `models.py`, `views.py`, `admin.py`, `migrations/`, `services/`.

### Transport App (`transport/`)
- **Models**: `Station`, `Journey`, `Leg`, `JourneySearch`, `Trip`
  - `Station.stop_id`: the Transitous station key, e.g. `de:09162:100` (not an IBNR)
  - `Leg.matches(other)`: same stations, times, train type and train number
  - `Trip`: represents a journey with `TripType` choices (AWAY, USER)
- **Services**:
  - `railway.py` → `RailwayService`: fetches from `https://api.transitous.org/api` (MOTIS 2)
    - `get_or_fetch_journeys()`: supports `mode` (arrival/departure) and `force_refresh` parameters
    - Allowed modes are in `TRANSIT_MODES` (rail, tram, bus; no long-distance coaches)
  - `mapper.py` → `JourneyMapper`: maps API JSON to ORM objects, skipping walks
  - `station_lookup.py` / `station_identity.py`: pick a city's main station and normalise stop ids
  - `journey_cache.py` → `JourneyCache`: returns the stored answer of an identical search
  - `duplicate_trains.py`: drops trains listed twice by different feeds

### Football App (`football/`)
- **Models**: `Team`, `Match`
- **Services**:
  - `matches.py` → `FootballService`: fetches from OpenLigaDB
  - `mapper.py` → `MatchMapper`: maps to ORM objects (contains `team_to_city` lookup)

### Encounters App (`encounters/`)
- **Services**:
  - `route_matcher.py` → `find_away_routes_for_match(match_id)`: finds journeys for an away team
  - `encounter_finder.py` → `find_encounters_for_trip(trip_id)`: calculates read-only encounters between trips on the same travel date, including shared stretches and coverage

### API App (`api/`)
- **Purpose**: Django REST Framework API providing RESTful endpoints
- **Serializers**:
  - `transport.py` → `JourneySerializer`, `TripSerializer`
  - `encounters.py` → `EncounterSerializer`
- **Endpoints**:
  - `GET /api/journeys/search/` → Search for train journeys (params: `origin`, `destination`, `datetime`, `mode`, `results`, `refresh`)
  - `GET /api/trips/` → List all user trips
  - `POST /api/trips/` → Create a new user trip
  - `GET /api/trips/{id}/` → Retrieve a specific trip
  - `PUT /api/trips/{id}/` → Update a trip (full)
  - `PATCH /api/trips/{id}/` → Update a trip (partial)
  - `DELETE /api/trips/{id}/` → Delete a trip
  - `GET /api/trips/{id}/encounters/` → Find encounters for a specific trip
- **Notes**:
  - Trip API only exposes USER trips (AWAY trips are protected)
  - No authentication configured — APIs are publicly accessible

---

## 5. External APIs

| Service | URL | Used By |
|---------|-----|---------|
| Transitous | `https://api.transitous.org/api` | `RailwayService` |
| OpenLigaDB | `https://api.openligadb.de/` | `FootballService` |

Transitous [usage policy](https://transitous.org/api/): open-source, non-commercial use only; send
a User-Agent with app name, version and contact; keep the attribution to Transitous and
OpenStreetMap; talk to the maintainers before exceeding 720 `/plan` requests per 24 hours.

---

## 6. Known Gaps / Open Tasks

- `football/services/mapper.py` has hardcoded `team_to_city` for Bundesliga only.
- No authentication configured — APIs are publicly accessible.
- No user FK on Trip model yet (planned for future authentication).

**Agents should NOT claim these features are complete.**

---

## 7. Dependencies

- Django >= 5.2.7
- djangorestframework >= 3.15.2
- python-dotenv >= 1.2.1
- certifi >= 2025.10.5
- Python >= 3.12

---

## 8. Environment

- `load_dotenv()` is called in `core/settings.py`.
- `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` are read from the environment (see `.env.example`); defaults are dev-only.
- Not production-ready (SQLite, no authentication).

## Agent skills

### Issue tracker

Issues and specs are tracked in GitHub Issues (`tjarkberding/FanRoute`) via the `gh` CLI; external PRs are not a triage surface. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
