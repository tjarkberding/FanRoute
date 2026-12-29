from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Any, Optional
from zoneinfo import ZoneInfo
import requests

from django.core.cache import cache

from transport.models import Journey, JourneySearch
from transport.services.journey_cache import JourneyCache
from transport.services.mapper import JourneyMapper, intermediate_stops
from transport.services.station_identity import station_key
from transport.services.station_lookup import best_match, city_query, with_umlauts

TRANSIT_MODES = "RAIL,TRAM,BUS"
APP_NAME = "FanRoute"
APP_VERSION = "0.1.0"
APP_CONTACT = "https://github.com/tjarkberding/FanRoute"
# Transitous requires app name, version and a contact on every request.
USER_AGENT = f"{APP_NAME}/{APP_VERSION} (+{APP_CONTACT})"
BERLIN_TIME = ZoneInfo("Europe/Berlin")
# Geocoding is restricted to rail so that bus stops cannot outrank a main station.
MAIN_STATION_MODES = "HIGHSPEED_RAIL,LONG_DISTANCE,REGIONAL_RAIL"
REQUEST_TIMEOUT = 10


class UnknownPlacesError(Exception):
    def __init__(self, fields: dict[str, str]):
        self.fields = fields
        super().__init__(fields)


class MalformedTransitousResponse(Exception):
    """Transitous returned a response that cannot be used."""


def _validate_itineraries(response: Any) -> list[dict]:
    if not isinstance(response, dict) or not isinstance(response.get("itineraries"), list):
        raise MalformedTransitousResponse("Missing or invalid itineraries")
    itineraries = response["itineraries"]
    for itinerary in itineraries:
        if not isinstance(itinerary, dict) or not isinstance(itinerary.get("legs"), list):
            raise MalformedTransitousResponse("Invalid itinerary legs")
        for leg in itinerary["legs"]:
            if not isinstance(leg, dict):
                raise MalformedTransitousResponse("Invalid leg")
            if leg.get("mode") == "WALK":
                continue
            try:
                intermediate_stops(leg)
            except ValueError as exc:
                raise MalformedTransitousResponse(str(exc)) from exc
            for key in ("from", "to"):
                place = leg.get(key)
                if not isinstance(place, dict):
                    raise MalformedTransitousResponse(f"Invalid leg {key}")
                if "stopId" in place and not isinstance(place["stopId"], str):
                    raise MalformedTransitousResponse(f"Invalid leg {key} stopId")
                if place.get("parentId") is not None and not isinstance(place["parentId"], str):
                    raise MalformedTransitousResponse(f"Invalid leg {key} parentId")
                if not (place.get("stopId") or place.get("parentId")):
                    raise MalformedTransitousResponse(f"Invalid leg {key} station id")
                if "name" in place and not isinstance(place["name"], str):
                    raise MalformedTransitousResponse(f"Invalid leg {key} name")
                for coord in ("lat", "lon"):
                    if coord in place and not isinstance(place[coord], (int, float)):
                        raise MalformedTransitousResponse(f"Invalid leg {key} {coord}")
            if leg.get("tripShortName") is not None and not isinstance(
                leg["tripShortName"], str
            ):
                raise MalformedTransitousResponse("Invalid train name")
            for scheduled, actual in (
                ("scheduledStartTime", "startTime"), ("scheduledEndTime", "endTime")
            ):
                value = leg.get(scheduled) or leg.get(actual)
                if not isinstance(value, str):
                    raise MalformedTransitousResponse("Missing leg time")
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise MalformedTransitousResponse("Invalid leg time") from exc
                if parsed.utcoffset() is None:
                    raise MalformedTransitousResponse("Leg time has no timezone")
    return itineraries


@dataclass(frozen=True)
class MainStation:
    """The station a city name resolves to."""

    geocode_id: str
    name: str

    @property
    def key(self) -> str:
        return station_key(self.geocode_id)


@dataclass(frozen=True)
class Endpoints:
    """The two stations of a journey search."""

    origin: MainStation
    destination: MainStation

    @property
    def search_keys(self) -> dict[str, str]:
        return {
            "search_origin_id": self.origin.key,
            "search_destination_id": self.destination.key,
        }


def _berlin_time(value: datetime) -> datetime:
    return value.replace(tzinfo=BERLIN_TIME) if value.utcoffset() is None else value


class RailwayService:
    def __init__(self):
        self.BASE_URL = "https://api.transitous.org/api"
        self.mapper = JourneyMapper()
        self.cache = JourneyCache()

    def get_or_fetch_journeys(
        self,
        origin: str,
        destination: str,
        earliest_time: datetime,
        latest_time: datetime,
        mode: str = "arrival",
        max_results: int = 3,
        force_refresh: bool = False,
        cache_empty: bool = False,
        cache_stations: bool = False,
        fetch_results: Optional[int] = None,
    ) -> list[Journey]:
        """
        Answer a search from the cache, or fetch it from the API.

        Args:
            origin: Origin city name
            destination: Destination city name
            earliest_time: Start of time window
            latest_time: End of time window
            mode: 'arrival' - filter by arrival_time window
                  'departure' - filter by departure_time window
            max_results: Maximum number of journeys to return
            force_refresh: If True, replace the cached answer by a fresh one
            cache_empty: If True, remember searches with no matching journeys
            cache_stations: If True, reuse successful station lookups
            fetch_results: Number of itineraries to request, defaulting to max_results

        Returns:
            List of Journey objects
        """
        mode = JourneySearch.Mode(mode)
        endpoints = self._find_endpoints(origin, destination, cache_stations=cache_stations)

        search: dict[str, Any] = {
            **endpoints.search_keys,
            "mode": mode,
            "earliest_time": _berlin_time(earliest_time),
            "latest_time": _berlin_time(latest_time),
            "max_results": max_results,
        }
        if not force_refresh:
            cached = self.cache.find(search)
            if cached or (cache_empty and cached is not None):
                return cached

        if mode == JourneySearch.Mode.ARRIVAL:
            time = {"arrival_time": search["latest_time"]}
        else:
            time = {"departure_time": search["earliest_time"]}
        api_journeys = self._plan_journeys(
            start=endpoints.origin.geocode_id,
            destination=endpoints.destination.geocode_id,
            results=fetch_results if fetch_results is not None else max_results,
            **time,
        )
        return self.cache.store(search, self.mapper.create_journeys(api_journeys), cache_empty)

    def get_journeys(
        self,
        start: str,
        destination: str,
        departure_time: Optional[datetime] = None,
        arrival_time: Optional[datetime] = None,
        results: int = 5,
    ) -> list[dict]:
        try:
            endpoints = self._find_endpoints(start, destination)
        except UnknownPlacesError:
            return []

        return self._plan_journeys(
            endpoints.origin.geocode_id, endpoints.destination.geocode_id,
            departure_time, arrival_time, results,
        )

    def _plan_journeys(
        self,
        start: str,
        destination: str,
        departure_time: Optional[datetime] = None,
        arrival_time: Optional[datetime] = None,
        results: int = 5,
    ) -> list[dict]:
        time = _berlin_time(arrival_time or departure_time or datetime.now(BERLIN_TIME))
        params = {
            "fromPlace": start,
            "toPlace": destination,
            # Transitous silently answers for another day when given microseconds.
            "time": time.isoformat(timespec="seconds"),
            "arriveBy": "true" if arrival_time else "false",
            "numItineraries": results,
            "detailedLegs": "false",
            "transitModes": TRANSIT_MODES,
        }
        return _validate_itineraries(self._get("/v6/plan", params))

    def _get(self, path: str, params: dict):
        response = requests.get(
            f"{self.BASE_URL}{path}", params=params, headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        try:
            return response.json()
        except ValueError as exc:
            raise MalformedTransitousResponse("Invalid JSON") from exc

    def get_and_save_journeys(
        self,
        start: str,
        destination: str,
        departure_time: Optional[datetime] = None,
        arrival_time: Optional[datetime] = None,
        results: int = 5,
    ) -> list[Journey]:
        return self.mapper.create_journeys(
            self.get_journeys(start, destination, departure_time, arrival_time, results)
        )

    def find_main_station(self, city: str) -> Optional[MainStation]:
        """Resolve a city name to that German city's most important rail station.

        The name of a particular German station is accepted as well.
        """
        query = city_query(city)
        best = self._geocode(query)
        if not best and (restored := with_umlauts(query)) != query:
            best = self._geocode(restored)
        return MainStation(geocode_id=best["id"], name=best["name"]) if best else None

    def _geocode(self, query: str) -> Optional[dict]:
        params = {
            "text": query,
            "type": "STOP",
            "mode": MAIN_STATION_MODES,
            "language": "de",
            "numResults": 10,
        }
        matches = self._get("/v1/geocode", params)
        if not isinstance(matches, list):
            raise MalformedTransitousResponse("Invalid geocode response")
        for match in matches:
            if (
                not isinstance(match, dict)
                or not isinstance(match.get("name"), str)
                or not isinstance(match.get("id"), str)
                or ("country" in match and not isinstance(match["country"], str))
                or not isinstance(match.get("importance", 0), (int, float))
                or not isinstance(match.get("areas", []), list)
                or any(not isinstance(area, dict) for area in match.get("areas", []))
                or any(not isinstance(area.get("name"), str) for area in match.get("areas", []))
            ):
                raise MalformedTransitousResponse("Invalid geocode match")
        return best_match(matches, query)

    def _find_endpoints(
        self, origin: str, destination: str, cache_stations: bool = False
    ) -> Endpoints:
        """Resolve both cities of a search."""
        def find_station(city):
            if not cache_stations:
                return self.find_main_station(city)
            key = f"journey_station:{sha256(city.encode()).hexdigest()}"
            station = cache.get(key)
            if station is None:
                station = self.find_main_station(city)
                if station is not None:
                    cache.set(key, station, timeout=None)
            return station

        start = find_station(origin)
        end = find_station(destination)
        fields = {}
        if not start:
            fields["origin"] = origin
        if not end:
            fields["destination"] = destination
        if fields:
            raise UnknownPlacesError(fields)
        return Endpoints(start, end)
