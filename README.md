# FanRoute

FanRoute is a Django-based application that helps football fans plan away trips and discover potential encounters with other fan groups traveling on the same matchday.

The repository currently contains a REST API backend. A React frontend is planned and has not yet been implemented.

## Features

- Search train journeys by origin, destination, time, and journey mode.
- Cache railway journeys in SQLite and optionally refresh them.
- Store football teams and matches.
- Find away-team routes for a match.
- Create and manage user trips.
- Find encounters between a user's trip and away-fan journeys.

## Technology

- Python 3.12+
- Django 5.2
- Django REST Framework
- SQLite
- `uv` for Python dependency management
- Deutsche Bahn transport REST API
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
└── frontend/               # Placeholder for the planned React frontend
```

## Getting started

### Prerequisites

- Python 3.12 or newer
- `uv`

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

The API is available at `http://127.0.0.1:8000/api/`.

Django's admin interface is available at `http://127.0.0.1:8000/admin/`.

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

### Journey search example

```text
GET /api/journeys/search/?origin=Berlin&destination=Munich&datetime=2026-03-28T14:00:00&mode=arrival&window_hours=2&refresh=false
```

Parameters:

- `origin`: departure station
- `destination`: arrival station
- `datetime`: target time in ISO 8601 format
- `mode`: `arrival` or `departure`
- `window_hours`: search window around the target time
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

## External services

- [DB transport REST](https://v6.db.transport.rest) supplies railway journey data.
- [OpenLigaDB](https://api.openligadb.de/) supplies football match data.

## Development status

The Django REST backend is under development. The frontend directory is only a template and does not yet provide the application UI.

Some areas are still incomplete, including authentication, a user relationship on trips, and support beyond the currently hardcoded Bundesliga team-to-city mapping.

## Configuration

The Django settings load environment variables through `python-dotenv`. For local development, no environment file is currently required.

The project is configured for development only:

- Django debug mode is enabled.
- All hosts are allowed.
- SQLite is used.
- No authentication is currently configured for the API.
