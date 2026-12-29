# FanRoute — Agent Instructions

FanRoute helps football fans plan away trips by showing where they might meet other fan groups on
the train. Django + DRF backend in `fanroute_backend/` (managed with `uv`, SQLite), React frontend
in `frontend/`. Domain vocabulary is in `GLOSSARY.md`.

## Commands

Backend, from `fanroute_backend/` with the venv active (`.\.venv\Scripts\Activate.ps1`):

```powershell
python manage.py test                               # all tests; or name an app or test module
ruff check .                                        # --fix repairs most findings
mypy .
python manage.py runserver
python manage.py create_test_data [--clean]         # --clean deletes and recreates it
python manage.py find_encounters --trip_id <id>
python manage.py update_fan_trips [--force]         # refresh the next Matchday's Fan group Trips
```

Starting `runserver` contacts OpenLigaDB and Transitous in the background to update Fan group Trips.
Set `FAN_TRIPS_UPDATE_ON_START=false` in `fanroute_backend/.env` or the environment to disable it.

Frontend, from `frontend/`:

```powershell
npm ci
npm run lint
npm run build
npm run smoke                       # needs Django running with create_test_data loaded
$env:SMOKE_MOCKS="1"; npm run smoke # mocked API, no backend needed
```

From the repo root, `python scripts/check_glossary.py` fails on terms `GLOSSARY.md` says to avoid.
CI (`.github/workflows/ci.yml`) runs all of these checks plus `makemigrations --check`.

## Conventions

- External-integration and business logic lives in `<app>/services/` as plain Python classes or
  functions, with little Django coupling. Views stay thin; encounter logic belongs in
  `encounters/services/`.
- A data source gets one class for HTTP fetching and a separate `mapper.py` class for ORM mapping.
- Services call `raise_for_status()` and let exceptions propagate; views and commands handle them.
- Tests live in `<app>/tests/` and mock `requests.get` (for example
  `patch("transport.services.railway.requests.get")`).
- UI texts are in German.

## Gotchas

- `Station.stop_id` is a Transitous station key such as `de:09162:100`, built by
  `transport/services/station_identity.py`. It is not an IBNR, although the API still exposes it
  under the name `ibnr`.
- The trips API exposes only USER trips. AWAY trips are protected.
- Vite proxies `/api` to `http://127.0.0.1:8000`, so the frontend needs the Django server.
- Live Transitous tests are skipped unless `FANROUTE_LIVE_TESTS=1` is set. Run them sparingly:
  `$env:FANROUTE_LIVE_TESTS="1"; python manage.py test transport.tests.test_integration`.
  Other tests that call real APIs are marked `@skip`.

## Transitous

Journey data comes from [Transitous](https://transitous.org/api/); football data from OpenLigaDB.
The Transitous usage policy allows open-source, non-commercial use only. Send a User-Agent with app
name, version and contact, keep the attribution to Transitous and OpenStreetMap, and talk to the
maintainers before exceeding 720 `/plan` requests per 24 hours.

## Known gaps

These are open, so describe them as unfinished:

- `team_to_city` in `football/services/mapper.py` covers Bundesliga clubs only; other teams map to
  `"Unknown"`.
- No authentication: the APIs are publicly accessible.
- `Trip` has no user foreign key yet.
- Not production-ready (SQLite, dev defaults; environment variables are in
  `fanroute_backend/.env.example`).

## Agent skills

### Issue tracker

Issues and specs are tracked in GitHub Issues (`tjarkberding/FanRoute`) via the `gh` CLI; external PRs are not a triage surface. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
