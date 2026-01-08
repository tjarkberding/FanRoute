from datetime import datetime
from typing import Optional
import requests

from transport.models import Journey
from transport.services.mapper import JourneyMapper


class RailwayService:
    def __init__(self):
        self.BASE_URL = "https://v6.db.transport.rest"
        self.mapper = JourneyMapper()


    #Tode: write tests with mocks for the function below
    def get_journeys(self,
                    start: str,
                    destination: str,
                    departure_time: Optional[datetime] = None,
                    arrival_time: Optional[datetime] = None,
                    results: int = 5) -> list[dict]:
        
        start_IBNR = self.__lookup_station_ids(start, limit=1)
        destination_IBNR = self.__lookup_station_ids(destination, limit=1)
        params = {
                    "from": start_IBNR[0]["id"],
                    "to": destination_IBNR[0]["id"],
                    "results": results
                }
                
        
        if arrival_time:
            params["arrival"] = arrival_time.isoformat()
        elif departure_time:
            params["departure"] = departure_time.isoformat()
        else:
            params["departure"] = datetime.now().isoformat()
            
        response = requests.get(f"{self.BASE_URL}/journeys", params=params)
        response.raise_for_status()
        return response.json().get("journeys", [])
    
    def get_and_save_journeys(self,
                              start: str,
                              destination: str,
                              departure_time: Optional[datetime] = None,
                              arrival_time: Optional[datetime] = None,
                              results: int = 5) -> list[Journey]:
        api_data = self.get_journeys(start, destination, departure_time, arrival_time, results)
        return self.mapper.create_journeys(api_data)


    def __lookup_station_ids(self, name: str, limit: int = 5) -> list[dict]: #ToDo: write tests with mocks for this function
            params = {"query": name, "poi": "false", "addresses": "false", "results": limit}
            r = requests.get(f"{self.BASE_URL}/locations", params=params)
            r.raise_for_status()
            return [
                {"name": item["name"], "id": item["id"]}
                for item in r.json()
                if item.get("type") in ("stop", "station")
            ]
    
