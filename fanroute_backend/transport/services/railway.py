from dataclasses import dataclass
from datetime import datetime
import re
from typing import Optional
from zoneinfo import ZoneInfo
import requests

from transport.models import Journey, JourneySearch
from transport.services.mapper import JourneyMapper
from transport.services.station_identity import station_key

TRANSIT_MODES = "RAIL,TRAM,BUS"
USER_AGENT = "FanRoute (https://github.com/tjarkberding/FanRoute)"
BERLIN_TIME = ZoneInfo("Europe/Berlin")
# Geocoding is restricted to rail so that bus stops cannot outrank a main station.
MAIN_STATION_MODES = "HIGHSPEED_RAIL,LONG_DISTANCE,REGIONAL_RAIL"
# City names the geocoder does not resolve to the intended German city by itself.
CITY_ALIASES = {"munich": "München", "frankfurt": "Frankfurt am Main"}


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


def _city_query(name: str) -> str:
    city = re.sub(r"\s+(hbf|hauptbahnhof)$", "", name.strip(), flags=re.IGNORECASE)
    return CITY_ALIASES.get(city.casefold(), city)


def _berlin_time(value: datetime) -> datetime:
    return value.replace(tzinfo=BERLIN_TIME) if value.utcoffset() is None else value


def _default_area(match: dict) -> str:
    return next((area["name"] for area in match.get("areas", []) if area.get("default")), "")


def _is_in_german_city(match: dict, city: str) -> bool:
    area = _default_area(match).casefold()
    city = city.casefold()
    # The prefix covers official names such as "Freiburg im Breisgau".
    return match.get("country") == "DE" and (area == city or area.startswith(f"{city} "))


class RailwayService:
    def __init__(self):
        self.BASE_URL = "https://api.transitous.org/api"
        self.mapper = JourneyMapper()

    def get_or_fetch_journeys(
        self,
        origin: str,
        destination: str,
        earliest_time: datetime,
        latest_time: datetime,
        mode: str = "arrival",
        max_results: int = 3,
        force_refresh: bool = False,
    ) -> list[Journey]:
        """
        Get journeys from DB or fetch from API.

        Args:
            origin: Origin city name
            destination: Destination city name
            earliest_time: Start of time window
            latest_time: End of time window
            mode: 'arrival' - filter by arrival_time window
                  'departure' - filter by departure_time window
            max_results: Maximum number of journeys to return
            force_refresh: If True, skip DB check and fetch fresh from API

        Returns:
            List of Journey objects
        """
        time_field = "arrival_time" if mode == "arrival" else "departure_time"
        endpoints = self._find_endpoints(origin, destination)
        if not endpoints:
            return []

        search_keys = endpoints.search_keys
        earliest_time, latest_time = _berlin_time(earliest_time), _berlin_time(latest_time)
        existing = Journey.objects.filter(
            **search_keys,
            **{f"{time_field}__gte": earliest_time},
            **{f"{time_field}__lte": latest_time},
        ).order_by(f"-{time_field}")
        search = {
            **search_keys,
            "mode": mode,
            "earliest_time": earliest_time,
            "latest_time": latest_time,
            "max_results": max_results,
        }

        if not force_refresh:
            cached = list(existing[:max_results])
            if len(cached) >= max_results or (
                cached and JourneySearch.objects.filter(**search).exists()
            ):
                return cached

        # Fetch from API. Always ask for a full result set: the same time yields
        # the same trains first, and already saved ones are not saved again.
        api_kwargs = {
            "start": endpoints.origin.geocode_id,
            "destination": endpoints.destination.geocode_id,
            "results": max_results,
        }
        if mode == "arrival":
            api_kwargs["arrival_time"] = latest_time
        else:
            api_kwargs["departure_time"] = earliest_time

        self.mapper.create_journeys(self._plan_journeys(**api_kwargs), **search_keys)

        # Return combined results from DB
        results = list(existing[:max_results])
        if results:
            JourneySearch.objects.get_or_create(**search)
        return results

    def get_journeys(
        self,
        start: str,
        destination: str,
        departure_time: Optional[datetime] = None,
        arrival_time: Optional[datetime] = None,
        results: int = 5,
    ) -> list[dict]:
        endpoints = self._find_endpoints(start, destination)
        if not endpoints:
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
        response = requests.get(
            f"{self.BASE_URL}/v6/plan", params=params, headers={"User-Agent": USER_AGENT}
        )
        response.raise_for_status()
        return response.json().get("itineraries", [])

    def get_and_save_journeys(
        self,
        start: str,
        destination: str,
        departure_time: Optional[datetime] = None,
        arrival_time: Optional[datetime] = None,
        results: int = 5,
    ) -> list[Journey]:
        endpoints = self._find_endpoints(start, destination)
        if not endpoints:
            return []

        api_data = self._plan_journeys(
            endpoints.origin.geocode_id, endpoints.destination.geocode_id,
            departure_time, arrival_time, results,
        )
        return self.mapper.create_journeys(api_data, **endpoints.search_keys)

    def find_main_station(self, city: str) -> Optional[MainStation]:
        """Resolve a city name to that German city's most important rail station."""
        query = _city_query(city)
        params = {
            "text": query,
            "type": "STOP",
            "mode": MAIN_STATION_MODES,
            "language": "de",
            "numResults": 10,
        }
        response = requests.get(
            f"{self.BASE_URL}/v1/geocode", params=params, headers={"User-Agent": USER_AGENT}
        )
        response.raise_for_status()
        candidates = [m for m in response.json() if _is_in_german_city(m, query)]
        if not candidates:
            return None
        best = max(candidates, key=lambda m: m.get("importance", 0))
        return MainStation(geocode_id=best["id"], name=best["name"])

    def _find_endpoints(self, origin: str, destination: str) -> Optional[Endpoints]:
        """Resolve both cities of a search, or None if either has no station."""
        start = self.find_main_station(origin)
        end = self.find_main_station(destination)
        return Endpoints(start, end) if start and end else None
