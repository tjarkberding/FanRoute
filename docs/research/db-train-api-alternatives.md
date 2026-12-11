# Replacing the dead Deutsche Bahn journey API

Researched 2026-12-09. Convention check: `docs/` holds only `agents/` and (per AGENTS.md) `adr/`; there is no `research/` or notes folder, so this file creates `docs/research/`.

Every claim cites its owner's page or source. "Live probe" means I ran the request myself on 2026-12-09 and saw the result. Anything I could not verify is marked **unverified**.

## 1. What the app calls today

Source: this repo.

- `fanroute_backend/transport/services/railway.py`: `RailwayService.BASE_URL = "https://v6.db.transport.rest"`. It uses plain `requests`.
  - `GET /locations?query=<name>&poi=false&addresses=false&results=1`. It keeps items whose `type` is `stop` or `station` and takes `id` and `name`.
  - `GET /journeys?from=<id>&to=<id>&results=N` plus either `arrival=<iso>` or `departure=<iso>`. It reads `response["journeys"]`.
- `pyhafas>=0.6.1` is in `pyproject.toml` but nothing in the code imports it. Only `requests` hits the API, so pyhafas is not part of the failure path.
- `fanroute_backend/transport/services/mapper.py` reads these fields from each journey:
  - `legs[]`, with `walking` legs skipped
  - `leg.origin.{id,name}` and `leg.destination.{id,name}`
  - `leg.departure` and `leg.arrival` (ISO strings)
  - `leg.line.productName` stored as `train_type`
  - `leg.line.fahrtNr` stored as `train_number`
- `Station.ibnr` is a unique `CharField`, filled from `origin.id`/`destination.id`.
- `Leg.matches()` compares origin, destination, departure, arrival and `train_number`. `encounters/services/encounter_finder.py` depends on it, so station ids and train numbers must be stable and consistent.
- `api/views/journeys.py` accepts `mode=arrival|departure`, a `window_hours` window and `refresh`. `get_or_fetch_journeys` caches in the DB and only calls the API for the missing count.
- The tests mock `requests.get` (`transport/tests/test_railway_service.py`), so they pass even though the real API is gone. `transport/tests/test_integration.py` makes real calls.

What the app needs from any replacement:

1. Station search by name.
2. Journeys from A to B, with an arrival-time mode and a departure-time mode.
3. Per leg: origin and destination (stable id and name), departure and arrival times, product (ICE/IC/RE) and train number, with walking legs identifiable.
4. Long-distance coverage in Germany.

## 2. Why it stopped working

Findings, newest first:

- **Live probe, 2026-12-09:** `v6.db.transport.rest` does not resolve. `nslookup` returns "Non-existent domain", and both `Invoke-WebRequest` and WebFetch report a name-resolution failure. `transport.rest` and `v6.vbb.transport.rest` still resolve, so the whole domain is not gone.
- **The host operator retired it.** In issue [public-transport/transport.rest#47 "Unstable API"](https://github.com/public-transport/transport.rest/issues/47), maintainer traines-source wrote on 2026-10-18: "I have now completely retired all v5.* and the v6.db API". The same maintainer then recommended Transitous: "I would rather recommend using the https://transitous.org API (consider usage policy)... possibly in conjunction with https://github.com/motis-project/motis-fptf-client".
- **Earlier warnings:** in [transport.rest#46](https://github.com/public-transport/transport.rest/issues/46) (closed 2026-08-24) derhuerst also recommends Transitous "for all use cases that are supported". [transport.rest#42](https://github.com/public-transport/transport.rest/issues/42) (Dec 2025) shows the DB, BVG and VBB instances already failing intermittently.
- **Root cause upstream:** DB shut off the HAFAS endpoint that `v6.db.transport.rest` wrapped.
  - [hafas-client issue #331 "DB: API is not available anymore"](https://github.com/public-transport/hafas-client/issues/331) (opened 2024-11-30). On 2024-12-09 traines-source reports the legacy HAFAS API "doesn't seem to return the prices anymore" and has become unstable, and that he started `db-vendo-client` as a replacement.
  - [hafas-client `p/db/readme.md`](https://github.com/public-transport/hafas-client/blob/main/p/db/readme.md): "The underlying DB HAFAS API seems to be shut off permanently. We recommend using db-vendo-client as a replacement... but the underlying APIs seem to have a much lower rate limit".
  - The commits that added this note are `2025-01-16` ("explain that the endpoint is down, link to alternative db-vendo-client") and `2025-04-10` ("explain that the endpoint is shut off permanently"), per the commit history of `p/db` in [hafas-client](https://github.com/public-transport/hafas-client/commits/main/p/db).
- **db-rest (the software behind the host):** [db-rest docs readme](https://github.com/derhuerst/db-rest/blob/6/docs/readme.md) says: "This API is not operational anymore. We recommend running your own instance or switching to an alternative."
- **pyhafas:** the upstream repo ([FahrplanDatenGarten/pyhafas](https://github.com/FahrplanDatenGarten/pyhafas)) is not archived. The last push is 2025-01-19, and it is the same date as the last PyPI release 0.6.1 in `uv.lock`. Its README ([raw](https://raw.githubusercontent.com/FahrplanDatenGarten/pyhafas/master/README.md)) lists no working DB profile fix. pyhafas is a client for HAFAS endpoints, and the DB one is gone, so it cannot help here. I did not verify its profile list line by line (**unverified**).

Conclusion: the failure is final. DB's HAFAS endpoint is gone, and the community host that wrapped it was retired on 2026-10-18 and its DNS record removed. There is nothing to repair on our side.

## 3. Candidates

### 3.1 Transitous (MOTIS 2 public instance) - best fit

- **Owner docs:** [transitous.org/api](https://transitous.org/api/), [MOTIS OpenAPI](https://raw.githubusercontent.com/motis-project/motis/master/openapi.yaml).
- **Access and cost:** no key, free. Base URL `https://api.transitous.org/api/`. Live probe: `GET /api/v1/geocode` returned 200 with `server: MOTIS v2.11.4` and a `link: <https://transitous.org/sources/>; rel="license"` header.
- **Usage policy** ([transitous.org/api](https://transitous.org/api/)):
  - Only for open-source, non-commercial projects. "Due to data source licences and resource prioritisation, commercial use is not allowed."
  - Send a User-Agent with app name, version and contact.
  - No hard rate limit, but more than 720 requests per 24 h of `/plan`, `/one-to-many` or `/one-to-all` counts as heavy use and needs a conversation with the maintainers first.
  - Best effort: "reserve the right to stop providing it to any consumer at any time". Publish your source under an open licence and follow the attribution rules (link to the sources page, OSM attribution).
- **Journey planning:** yes. `GET /api/v6/plan` takes `fromPlace`, `toPlace` (stop ids), `time`, `arriveBy`, `numItineraries`, `transitModes`, `maxTransfers`, `searchWindow`, `detailedLegs` and more ([openapi.yaml](https://raw.githubusercontent.com/motis-project/motis/master/openapi.yaml)). `arriveBy=true` maps to our `mode=arrival`.
- **Station search:** `GET /api/v1/geocode?text=...&type=STOP` ([openapi.yaml](https://raw.githubusercontent.com/motis-project/motis/master/openapi.yaml)).
- **Long-distance coverage:** the German source feed is DELFI GTFS (licence CC-BY-4.0) plus DELFI GTFS-RT, listed in [transitous `feeds/de.json`](https://github.com/public-transport/transitous/blob/main/feeds/de.json). Live probe, Berlin Hbf to München Hbf: returned `mode: HIGHSPEED_RAIL`, `agencyName: DB Fernverkehr AG` and `tripShortName: "ICE 1107"`, including a connection with one transfer via Hannover Hbf. The live probe also showed `departureTimestampReason: NO_RT_DATA` on those legs, so realtime was absent for them.
- **Response shape** (`/api/v6/plan`, from the live probe and the [Leg schema](https://raw.githubusercontent.com/motis-project/motis/master/openapi.yaml)):
  - `itineraries[]` with `startTime`, `endTime`, `duration`, `transfers` and `legs[]`.
  - Each leg has `mode` (`WALK`, `HIGHSPEED_RAIL`, `REGIONAL_RAIL`, ...), `from` and `to` places (`name`, `stopId`, optional `parentId`, `lat`, `lon`, `track`), `startTime`/`endTime` and `scheduledStartTime`/`scheduledEndTime` in UTC `Z` form, `tripId`, `tripShortName` (e.g. `"ICE 1107"`), `displayName`, `routeShortName`, `headsign`, `agencyName`, `realTime`.
  - Walking legs are `mode: "WALK"` with no trip fields.
  - `category` exists but the schema says it is "not available for GTFS datasets by default".
- **Python client:** none found. `pip index versions motis-client` and `pymotis` found nothing on PyPI. The owner ships an OpenAPI spec and clients for JS/TS, C++/Qt, Rust, Perl and Kotlin ([transitous.org/api](https://transitous.org/api/)). Plain `requests` is enough, which is how the app works today.
- **Self-host option:** [MOTIS](https://github.com/motis-project/motis) is MIT-licensed. Quick start: download the release, give it an OSM `.pbf` plus GTFS zips, then `./motis config`, `./motis import`, `./motis server` (port 8080). It can ingest GTFS-RT and SIRI. This removes the non-commercial and rate-limit constraints, but the DELFI data licence (CC-BY-4.0, per `feeds/de.json`) and the operations burden remain.

### 3.2 db-vendo-client (JavaScript; unofficial bahn.de / DB Navigator APIs)

- **Owner docs:** [repo readme](https://github.com/public-transport/db-vendo-client), [docs/db-apis.md](https://github.com/public-transport/db-vendo-client/blob/main/docs/db-apis.md).
- It is a Node.js library (ISC licence), not a hosted service. The `db-rest` example server can wrap it, but nobody hosts that for us (see section 2). It supports `journeys()`, `locations()`, `departures()`, `arrivals()` and `trip()`. It uses the bahn.de web API and the DB Navigator API, which need no key ([docs/db-apis.md](https://github.com/public-transport/db-vendo-client/blob/main/docs/db-apis.md)).
- Its own readme warns that the DB APIs are "subject to haphazard blocking and have become very unreliable", quotas are 60 requests/min (IPv4) for `db` and `dbnav` with aggressive blocking for `dbweb`, and "Strictly speaking, permission is necessary to use this library with the DB APIs". The readme itself points to MOTIS/Transitous as an alternative.
- Open issues about blocking: [#50 "403 Forbidden from app.services-bahn.de"](https://github.com/public-transport/db-vendo-client/issues/50), [#46 "dbnav: Access Denied"](https://github.com/public-transport/db-vendo-client/issues/46).
- Using it would mean running a Node sidecar, and the legal basis is unclear. I would not build on it.
- Python client: none. The Perl module `Travel::Routing::DE::DBRIS` exists on metacpan but is third-party and I did not review it (**unverified**).

### 3.3 DB API Marketplace (official, developers.deutschebahn.com)

Catalogue at [developers.deutschebahn.com/db-api-marketplace/apis/product](https://developers.deutschebahn.com/db-api-marketplace/apis/product) (page 1 of 2 read; page 2 **unverified**). The old "Timetables", "Fahrplan" and "StaDa" products named in the task are not on page 1 of the catalogue, and I could not fetch a Timetables product page (404). Whether they were retired is **unverified**.

| Product | What it does | Access and cost | Fits? |
| --- | --- | --- | --- |
| [OpenBoards](https://developers.deutschebahn.com/db-api-marketplace/apis/product/open-boards) | Departure/arrival boards and via stops for German stations | Register, free plan, 10 requests/s, no guaranteed service time | No journey search, boards only. DB attribution is required if its data reaches OSM; the [spline.de feed note in Transitous](https://github.com/public-transport/transitous/blob/main/feeds/de.json) adds "Commercial use requires written permission from DB". |
| [RIS::Connections (DB Transporteure)](https://developers.deutschebahn.com/db-api-marketplace/apis/product/ris-connections-transporteure) | Connection options for arrivals at a station and onward journeys | Only for "Vertriebspartner der Deutschen Bahn AG" after review, by email to ris-api@deutschebahn.com, price on request | Not realistic for a hobby project. Also described as connections from a station arrival, not an A-to-B planner. |
| [RIS::Journeys (DB Transporteure)](https://developers.deutschebahn.com/db-api-marketplace/apis/product/ris-journeys-transporteure) | Information on single train runs | Email request, approval, paid, price on request | Not a planner. |
| [RIS::Stations](https://developers.deutschebahn.com/db-api-marketplace/apis/product/ris-stations) | Station data, full-text search by name | Free 2-month test (10 requests/s, 10,000 requests/month), then 4,200 to 84,000 EUR/year | Stations only. |

The RIS::Boards API (key needed, no route planning) is described in [db-vendo-client docs/db-apis.md](https://github.com/public-transport/db-vendo-client/blob/main/docs/db-apis.md); I did not open its Marketplace page. No official DB product I found offers free A-to-B journey planning. Python clients for these: none found (**unverified** for completeness).

### 3.4 Other HAFAS endpoints (pyhafas / hafas-client profiles)

Other German HAFAS profiles exist (for example regional transport companies), but DB long-distance trains are not available through them, and the app needs ICE/IC coverage. The ÖBB profile is mentioned in the [db-rest docs](https://github.com/derhuerst/db-rest/blob/6/docs/readme.md) only as an alternative, and I did not verify whether it returns German long-distance journeys (**unverified**). Not recommended.

### 3.5 motis-fptf-client

[motis-fptf-client](https://github.com/motis-project/motis-fptf-client) is a JavaScript client that returns FPTF data and is meant as a drop-in for hafas-client and db-vendo-client, with a built-in `transitous` profile. It calls itself "an early version". No use for a Python backend, except as a reference for how to translate MOTIS output into the old shape.

## 4. Recommendation

Decision (2026-12-09): stay on the public instance for the prototype; self-hosting MOTIS is the later option.

Use **Transitous / MOTIS 2** (`https://api.transitous.org/api/v6/plan` and `/api/v1/geocode`) through plain `requests`, behind the existing `RailwayService` interface. It is the only candidate that is free, keyless, hosted, covers German long-distance trains and plans A-to-B journeys, and it is what both maintainers of the retired host recommend. If the project must be commercial, or traffic grows beyond a few hundred plan requests per day, self-host MOTIS (MIT) with DELFI GTFS rather than staying on the public instance.

### Migration effort for RailwayService / JourneyMapper

Small to medium, about 1 to 2 days including tests. The public methods and the API view stay the same.

1. `railway.py`:
   - Change `BASE_URL` and send a descriptive `User-Agent`.
   - `__lookup_station_ids` becomes `GET /api/v1/geocode?text=<name>&type=STOP` and takes the first `STOP` match. Matches are not guaranteed to be the main station for a city name, so test with the football cities.
   - `get_journeys` becomes `GET /api/v6/plan` with `fromPlace`, `toPlace`, `time` and `arriveBy=true|false`. Use `numItineraries` (note the OpenAPI says it only applies with `timetableView=true`, the default) and `detailedLegs=false` to shrink responses.
   - Return `response["itineraries"]`.
2. `mapper.py`:
   - Read `from`/`to` instead of `origin`/`destination` and `startTime`/`endTime` instead of `departure`/`arrival`.
   - Skip legs with `mode == "WALK"` instead of `walking`.
   - Map `train_type` and `train_number` from `tripShortName` (a combined string like `"ICE 1107"`), splitting category and number.
   - Itineraries have no top-level `legs[0]` quirks. The first and last legs may be walks (the existing code also takes the first and last leg for journey endpoints).
3. Tests: update the fixtures in `test_railway_service.py` and `test_journey_mapper.py`, and rewrite the URL assertion at line 247. The mocks hide the outage, so add one opt-in live test.
4. Docs: AGENTS.md section 4 and 5, README line 179, `.github/copilot-instructions.md` lines 22 and 64, which all name `v6.db.transport.rest`. `scripts/check_glossary.py` runs in CI and fails on the terms `GLOSSARY.md` says to avoid, so keep its vocabulary in new docs.
5. Drop `pyhafas` from `pyproject.toml` since it is unused (separate cleanup, optional).

### Main risks

- **Station identity breaks `Leg.matches` and encounters (highest risk).** MOTIS stop ids are GTFS ids such as `de-DELFI_de:11000:900003200`, not IBNR/EVA numbers like `8011160`. The same station can come back with platform-level ids: München Hbf appeared as `de-DELFI_de:09162:100:11:15`, `...:22:22` and `...:11:12`, with `parentId: de-DELFI_de:09162:100`, in a single live response. Geocode also returned ids with a different dataset prefix (`at-Railway-Current-Reference-Data-2026_de:09162:100:11:11`). If `Station.ibnr` stores whichever id arrives, one station becomes many rows, and `Leg.matches` (which compares `origin_id`/`destination_id`) stops matching legs that really are the same train. Normalise to `parentId` when present, and decide the id format before migrating. Existing rows and `create_test_data` use real IBNRs (`8000080`, `8000096`, ...) and would not line up either. Mapping DELFI stops to EVA numbers is **unverified** as to what is available. `transitous feeds/de.json` mentions an "evaNr" extra feed for realtime, which suggests a mapping exists.
- **Train number format.** The old `fahrtNr` was numeric. `tripShortName` is a string such as `"ICE 1107"`. Number parsing for regional trains and the S-Bahn was not checked (**unverified**).
- **Public-instance policy.** Non-commercial and open-source only, best effort, and more than 720 `/plan` requests per 24 h is flagged. Each uncached search is 1 plan request plus 2 geocode requests. The existing DB cache in `get_or_fetch_journeys` helps. The policy also asks for a contact in the User-Agent.
- **Realtime.** Live responses showed `NO_RT_DATA` on the legs I fetched. Delays may be absent. The app only needs scheduled times, so this matters little.
- **Time zones.** Responses use UTC `Z` timestamps, and the mapper's `fromisoformat` will return aware datetimes. Check `USE_TZ` in `core/settings.py` against that and against the naive datetimes from the view (I did not check this).
- **Itinerary variety.** The first itineraries for a given query can include odd long routes (my live probe returned a 7-hour option with a transfer next to a direct ICE), so `results` and `transitModes` filtering may need tuning. Not verified beyond that one probe.
- **API versioning.** `/api/v6/plan` is the current path in the OpenAPI doc, with older v1 to v5 kept. Pin the version and watch release notes.
- **Data quality.** DELFI timetable data may differ from DB's own data (the [db-rest docs](https://github.com/derhuerst/db-rest/blob/6/docs/readme.md) say GTFS feeds "may have lower data quality and coverage than Deutsche Bahn's own data").
