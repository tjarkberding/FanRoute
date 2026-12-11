from datetime import datetime, timedelta
from typing import Optional
import requests

from transport.models import Journey
from transport.services.mapper import JourneyMapper


APP_NAME = "FanRoute"
APP_VERSION = "0.1.0"
APP_CONTACT = "https://github.com/tjarkberding/FanRoute"
# Transitous requires app name, version and a contact on every request.
USER_AGENT = f"{APP_NAME}/{APP_VERSION} (+{APP_CONTACT})"


class RailwayService:
    def __init__(self):
        self.BASE_URL = "https://v6.db.transport.rest"
        self.HEADERS = {"User-Agent": USER_AGENT}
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

        start_IBNR = self.__lookup_station_ids(start, limit=1)
        destination_IBNR = self.__lookup_station_ids(destination, limit=1)
        params = {
            "from": start_IBNR[0]["id"],
            "to": destination_IBNR[0]["id"],
            "results": results,
        }

        if arrival_time:
            params["arrival"] = arrival_time.isoformat()
        elif departure_time:
            params["departure"] = departure_time.isoformat()
        else:
            params["departure"] = datetime.now().isoformat()

        response = requests.get(
            f"{self.BASE_URL}/journeys", params=params, headers=self.HEADERS
        )
        response.raise_for_status()
        return response.json().get("journeys", [])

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
    ) -> list[dict]:  # ToDo: write tests with mocks for this function
        params = {"query": name, "poi": "false", "addresses": "false", "results": limit}
        r = requests.get(
            f"{self.BASE_URL}/locations", params=params, headers=self.HEADERS
        )
        r.raise_for_status()
        return [
            {"name": item["name"], "id": item["id"]}
            for item in r.json()
            if item.get("type") in ("stop", "station")
        ]
