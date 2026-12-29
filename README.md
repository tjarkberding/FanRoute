# FanRoute

FanRoute is a Django-based application that helps football fans plan away trips and discover potential encounters with other fan groups traveling on the same matchday.

The repository contains a Django REST API backend and an early React frontend that lets you search for train journeys, pick a trip and view its possible encounters.

## Features

- Search train journeys by origin, destination, time, and journey mode.
- Cache railway journeys in SQLite and optionally refresh them.
- Store football teams and matches.
- Find away-team routes for a match.
- Create and manage user trips.
- Calculate encounters between a user's trip and away-fan trips without storing them.
- Search journeys and view trips with their potential encounters in a React web UI.

## Technology

- Python 3.12+
- Django 5.2
- Django REST Framework
- SQLite
- `uv` for Python dependency management
- React 19, TypeScript, Vite, and Tailwind CSS 4 (frontend)
- Transitous (MOTIS 2) journey API
- OpenLigaDB

## Project structure

```text
FanRoute/
├── fanroute_backend/       # Django project and backend apps
│   ├── api/                # REST API views and serializers
│   ├── encounters/         # Encounter and route-matching domain logic
│   ├── football/           # Team and match models and services
│   ├── transport/          # Station, journey, leg, and trip models
│   └── core/               # Django project settings and URLs
└── frontend/               # React + TypeScript + Vite app
    └── src/
        ├── api/            # API client
        ├── components/     # Journey search, trip list and encounters
        └── types/          # Shared TypeScript types
```

## Getting started

### Prerequisites

- Python 3.12 or newer
- `uv`
- Node.js and npm (for the frontend)

### Install dependencies

```bash
cd fanroute_backend
uv sync
```

### Initialize the database

```bash
python manage.py migrate
```

### Run the development server

```bash
python manage.py runserver
```

On startup, the server updates Fan group Trips in the background by contacting OpenLigaDB and
Transitous. Set `FAN_TRIPS_UPDATE_ON_START=false` in `fanroute_backend/.env` or the environment
to disable this automatic update. File-change reloads do not trigger another update.

The API is available at `http://127.0.0.1:8000/api/`.

Django's admin interface is available at `http://127.0.0.1:8000/admin/`.

### Run the frontend

In a second terminal, with the backend running:

```bash
cd frontend
npm install
npm run dev
```

The app is served at `http://localhost:5173`. Vite proxies `/api` requests to the backend at `http://127.0.0.1:8000`.

Other scripts:

```bash
npm run build     # type-check and build
npm run lint      # oxlint
npm run smoke     # Playwright smoke test (starts Vite; needs backend with sample data, or SMOKE_MOCKS=1)
npm run preview   # preview production build
```

To get sample data to look at, run `python manage.py create_test_data` in `fanroute_backend`.

## API overview

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/journeys/search/` | Search for train journeys |
| `GET` | `/api/trips/` | List user trips |
| `POST` | `/api/trips/` | Create a user trip |
| `GET` | `/api/trips/{id}/` | Retrieve a user trip |
| `PUT` | `/api/trips/{id}/` | Replace a user trip |
| `PATCH` | `/api/trips/{id}/` | Update a user trip |
| `DELETE` | `/api/trips/{id}/` | Delete a user trip |
| `GET` | `/api/trips/{id}/encounters/` | Find encounters for a trip |

Encounter results are calculated on each request. Each entry identifies the fan group's trip
and a shared stretch, the user's journey IDs containing it, and all distinct fan journey options.
Coverage is the number of fan options containing the stretch out of the total; it is not a
probability. Results are ordered by coverage share, then departure time.

### Journey search example

```text
GET /api/journeys/search/?origin=Berlin&destination=Munich&datetime=2026-03-28T14:00:00&mode=arrival&window_hours=4&refresh=false
```

Parameters:

- `origin`: departure station
- `destination`: arrival station
- `datetime`: target time in ISO 8601 format
- `mode`: `arrival` or `departure`
- `window_hours`: search window in hours (default: four), forward from the target time for
  departures and backward from it for arrivals
- `refresh`: set to `true` to bypass cached journeys

## Management commands

Create idempotent test data:

```bash
python manage.py create_test_data
```

Delete existing test data and recreate it:

```bash
python manage.py create_test_data --clean
```

Find encounters for a trip:

```bash
python manage.py find_encounters --trip_id <id>
```

Refresh the next Matchday's Fan group Trips, including intermediate stops:

```bash
python manage.py update_fan_trips --force
```

Fan group Trips searched before intermediate stops were saved need a fresh search to include them.

## Tests

Run the complete test suite:

```bash
cd fanroute_backend
python manage.py test
```

Run tests for an individual app:

```bash
python manage.py test transport
python manage.py test football
python manage.py test encounters
python manage.py test api
```

Frontend end-to-end smoke test (requires both servers running, test data created, and Playwright browsers installed):

```bash
cd frontend
node e2e-smoke.mjs
```

## External services

- [Transitous](https://transitous.org/api/) supplies journey data. It is free for open-source, non-commercial use ([data sources](https://transitous.org/sources/), map data © OpenStreetMap contributors).
- [OpenLigaDB](https://api.openligadb.de/) supplies football match data.

## Development status

The Django REST backend is under development. The frontend is an early version: it searches journeys, lists user trips and shows encounters for the selected trip, but it cannot yet create, edit or delete trips. Its UI text is in German.

Some areas are still incomplete, including authentication, a user relationship on trips, and support beyond the currently hardcoded Bundesliga team-to-city mapping.

## Configuration

Settings are read from environment variables, loaded from `fanroute_backend/.env` via `python-dotenv`. Copy the example file to get started:

```bash
cd fanroute_backend
cp .env.example .env
```

| Variable | Default | Description |
|---|---|---|
| `DJANGO_SECRET_KEY` | insecure dev key | Django secret key. Set this in any shared or deployed environment. |
| `DJANGO_DEBUG` | `true` | Set to `false` outside development. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated list of allowed hosts. |
| `FAN_TRIPS_LEAGUE` | `bl1` | OpenLigaDB league used by `update_fan_trips`. |
| `FAN_TRIPS_UPDATE_ON_START` | `true` | Set to `false` to disable the development server's startup update. |

The project is still development-oriented: it uses SQLite and no authentication is configured for the API, so it is not production-ready.
