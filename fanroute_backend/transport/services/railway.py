from datetime import datetime
import re
from typing import Optional
from zoneinfo import ZoneInfo
import requests

from transport.models import Journey
from transport.services.mapper import JourneyMapper

TRANSIT_MODES = "RAIL,TRAM,BUS"
USER_AGENT = "FanRoute (https://github.com/tjarkberding/FanRoute)"
BERLIN_TIME = ZoneInfo("Europe/Berlin")
CITY_STATIONS = {
    "berlin": ("Berlin Hauptbahnhof", {"berlinhbf"}, (52.3, 52.7, 13.0, 13.8)),
    "münchen": ("München Hbf", {"münchenhbf"}, (48.0, 48.3, 11.3, 11.8)),
    "frankfurt": ("Frankfurt(Main)Hbf", {"frankfurtmainhbf", "frankfurtammainhbf"},
                  (49.95, 50.2, 8.5, 8.8)),
    "dortmund": ("Dortmund Hbf", {"dortmundhbf"}, (51.4, 51.6, 7.3, 7.6)),
}


def _berlin_time(value: datetime) -> datetime:
    return value.replace(tzinfo=BERLIN_TIME) if value.utcoffset() is None else value


def _station_name(name: str) -> str:
    name = re.sub(r"^s\s*\+\s*u\s+", "", name.strip(), flags=re.IGNORECASE)
    name = name.casefold().replace("hauptbahnhof", "hbf")
    return "".join(char for char in name if char.isalnum())


def _is_city_station(item: dict, city: tuple) -> bool:
    min_lat, max_lat, min_lon, max_lon = city[2]
    return (
        _station_name(item["name"]) in city[1]
        and min_lat <= item.get("lat", 0) <= max_lat
        and min_lon <= item.get("lon", 0) <= max_lon
    )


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
        origin_stops = self.__lookup_station_ids(origin, limit=1)
        destination_stops = self.__lookup_station_ids(destination, limit=1)
        if not origin_stops or not destination_stops:
            return []

        origin_id, destination_id = origin_stops[0]["id"], destination_stops[0]["id"]
        earliest_time, latest_time = _berlin_time(earliest_time), _berlin_time(latest_time)
        existing = Journey.objects.filter(
            origin__stop_id=origin_id,
            destination__stop_id=destination_id,
            **{f"{time_field}__gte": earliest_time},
            **{f"{time_field}__lte": latest_time},
        ).order_by(f"-{time_field}")

        if not force_refresh:
            if existing.count() >= max_results:
                return list(existing[:max_results])

            needed = max_results - existing.count()
        else:
            needed = max_results

        # Fetch from API
        api_kwargs = {"start": origin_id, "destination": destination_id, "results": needed}
        if mode == "arrival":
            api_kwargs["arrival_time"] = latest_time
        else:
            api_kwargs["departure_time"] = earliest_time

        self.mapper.create_journeys(self._plan_journeys(**api_kwargs))

        # Return combined results from DB
        return list(existing[:max_results])

    def get_journeys(
        self,
        start: str,
        destination: str,
        departure_time: Optional[datetime] = None,
        arrival_time: Optional[datetime] = None,
        results: int = 5,
    ) -> list[dict]:

        start_stops = self.__lookup_station_ids(start, limit=1)
        destination_stops = self.__lookup_station_ids(destination, limit=1)
        if not start_stops or not destination_stops:
            return []

        return self._plan_journeys(
            start_stops[0]["id"], destination_stops[0]["id"],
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
        params = {
            "fromPlace": start,
            "toPlace": destination,
            "time": _berlin_time(
                arrival_time or departure_time or datetime.now(BERLIN_TIME)
            ).isoformat(),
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
        api_data = self.get_journeys(
            start, destination, departure_time, arrival_time, results
        )
        return self.mapper.create_journeys(api_data)

    def __lookup_station_ids(
        self, name: str, limit: int = 5
    ) -> list[dict]:
        city = CITY_STATIONS.get(name.strip().casefold())
        params = {"text": city[0] if city else name, "type": "STOP"}
        r = requests.get(
            f"{self.BASE_URL}/v1/geocode", params=params, headers={"User-Agent": USER_AGENT}
        )
        r.raise_for_status()
        return [
            {"name": item["name"], "id": item.get("parentId") or item["id"]}
            for item in r.json()
            if item.get("type") == "STOP"
            and (not city or _is_city_station(item, city))
        ][:limit]
