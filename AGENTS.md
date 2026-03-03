# FanRoute — Agent Instructions

This file provides operational guidance for AI coding agents working in this repository.

---

## 1. Project Overview

- **Type**: Full-stack web application — Django backend (`fanroute_backend`) + React frontend (planned).
- **Purpose**: Help football fans plan away trips by scanning for potential encounters with other fan groups.
- **Backend**: Django 5.2.7 with three apps: `transport`, `football`, `encounters`.
- **Frontend**: React (to be developed) — will consume Django APIs.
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
```

### Run Single Test File
```powershell
python manage.py test transport.tests.test_railway_service
```

### Run Tests from Root (PowerShell One-Liner)
```powershell
& .\fanroute_backend\.venv\Scripts\Activate.ps1; cd .\fanroute_backend; python manage.py test
```

### Migrations
```powershell
python manage.py makemigrations
python manage.py migrate
```

---

## 3. Code Style Guidelines

### General Principles
- Keep services in `<app>/services/` as plain Python classes — avoid heavy Django coupling inside services.
- Follow the **Service + Mapper pattern**: one class for HTTP fetching, one for ORM mapping.
- Place external-integration and business logic in `<app>/services/`.
- Domain logic belongs in `encounters/services/`, not in views.

### Naming Conventions
- **Models**: `PascalCase` (e.g., `Station`, `Journey`, `Encounter`).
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
      mock_get.return_value = MagicMock(json=lambda: {"journeys": []})
      mock_get.return_value.raise_for_status = lambda: None
      journeys = svc.get_journeys("A", "B")
  ```
- Run tests locally before opening a PR.

---

## 4. Architecture & Key Files

### Django Project Root
`fanroute_backend/` — contains `manage.py` and `pyproject.toml`.

### Settings & URLs
- `core/settings.py` — DEBUG=True, ALLOWED_HOSTS=["*"]
- `core/urls.py`

### App Structure
Each app has: `models.py`, `views.py`, `admin.py`, `migrations/`, `services/`.

### Transport App (`transport/`)
- **Models**: `Station`, `Journey`, `Leg`
- **Services**:
  - `railway.py` → `RailwayService`: fetches from `https://v6.db.transport.rest`
  - `mapper.py` → `JourneyMapper`: maps API JSON to ORM objects

### Football App (`football/`)
- **Models**: `Team`, `Match`
- **Services**:
  - `matches.py` → `FootballService`: fetches from OpenLigaDB
  - `mapper.py` → `MatchMapper`: maps to ORM objects (contains `team_to_city` lookup)

### Encounters App (`encounters/`)
- **Models**: `Encounter`, `AwayTrip`
- **Services**:
  - `route_matcher.py` → `find_away_route_for_match(match_id)` — incomplete

---

## 5. External APIs

| Service | URL | Used By |
|---------|-----|---------|
| Deutsche Bahn | `https://v6.db.transport.rest` | `RailwayService` |
| OpenLigaDB | `https://api.openligadb.de/` | `FootballService` |

---

## 6. Known Gaps / Open Tasks

- `encounters/services/route_matcher.py` is incomplete.
- `football/services/mapper.py` has hardcoded `team_to_city` for Bundesliga only.
- No API endpoints wired up yet.
- `requests` should be added as explicit dependency in `pyproject.toml`.
- Tests for `football` and `encounters` apps are empty.
- `football/services/service_test` (no `.py`) is not integrated into test suite.

**Agents should NOT claim these features are complete.**

---

## 7. Dependencies

- Django >= 5.2.7
- pyhafas >= 0.6.1
- python-dotenv >= 1.2.1
- certifi >= 2025.10.5
- Python >= 3.12

---

## 8. Environment

- `load_dotenv()` is called in `core/settings.py`.
- No `.env` in repo; secret key is hardcoded.
- DEBUG=True — not production-ready.
