from datetime import datetime
from typing import Optional
import requests


class RailwayService:
    def __init__(self):
        self.BASE_URL = "https://v6.db.transport.rest"


    #Tode: write tests with mocks for the function below
    def get_journeys(self,
                    start: str,
                    destination: str,
                    departure_time: Optional[datetime] = None,
                    arrival_time: Optional[datetime] = None,
                    results: int = 5):
        
        start_IBNR = self.__lookup_station_ids(start, limit=1)
        destination_IBNR = self.__lookup_station_ids(destination, limit=1)
        print(start_IBNR, destination_IBNR)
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


    def __lookup_station_ids(self, name: str, limit: int = 5) -> list[dict]: #ToDo: write tests with mocks for this function
            params = {"query": name, "poi": "false", "addresses": "false", "results": limit}
            r = requests.get(f"{self.BASE_URL}/locations", params=params)
            r.raise_for_status()
            return [
                {"name": item["name"], "id": item["id"]}
                for item in r.json()
                if item.get("type") in ("stop", "station")
            ]
    
