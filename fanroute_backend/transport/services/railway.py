from datetime import datetime
from typing import Optional
import requests

from transport.models import Journey
from transport.services.mapper import JourneyMapper

TRANSIT_MODES = "RAIL,TRAM,BUS"
USER_AGENT = "FanRoute (https://github.com/tjarkberding/FanRoute)"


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

        if not force_refresh:
            # Try to get existing journeys from DB
            existing = Journey.objects.filter(
                origin__name__icontains=origin,
                destination__name__icontains=destination,
                **{f"{time_field}__gte": earliest_time},
                **{f"{time_field}__lte": latest_time},
            ).order_by(f"-{time_field}")

            if existing.count() >= max_results:
                return list(existing[:max_results])

            needed = max_results - existing.count()
        else:
            needed = max_results

        # Fetch from API
        api_kwargs = {"start": origin, "destination": destination, "results": needed}
        if mode == "arrival":
            api_kwargs["arrival_time"] = latest_time
        else:
            api_kwargs["departure_time"] = earliest_time

        self.get_and_save_journeys(**api_kwargs)

        # Return combined results from DB
        return list(
            Journey.objects.filter(
                origin__name__icontains=origin,
                destination__name__icontains=destination,
                **{f"{time_field}__gte": earliest_time},
                **{f"{time_field}__lte": latest_time},
            ).order_by(f"-{time_field}")[:max_results]
        )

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

        params = {
            "fromPlace": start_stops[0]["id"],
            "toPlace": destination_stops[0]["id"],
            "time": (arrival_time or departure_time or datetime.now()).isoformat(),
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
        params = {"text": name, "type": "STOP"}
        r = requests.get(
            f"{self.BASE_URL}/v1/geocode", params=params, headers={"User-Agent": USER_AGENT}
        )
        r.raise_for_status()
        return [
            {"name": item["name"], "id": item.get("parentId") or item["id"]}
            for item in r.json()
            if item.get("type") == "STOP"
        ][:limit]
