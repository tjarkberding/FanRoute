from datetime import datetime
from transport.models import Station, Journey, Leg

class JourneyMapper:
    
    def create_journeys(self, api_journeys: list[dict]) -> list[Journey]:
        return [
            journey for data in api_journeys
            if (journey := self._create_journey(data)) is not None
        ]
        
    def _create_journey(self, data: dict) -> Journey | None:
        legs_data = data.get('legs', [])
        if not legs_data:
            return None
        
        first_leg = legs_data[0]
        last_leg = legs_data[-1]
        
        journey = Journey.objects.create(
            origin = self._get_or_create_station(first_leg['origin']),
            destination = self._get_or_create_station(last_leg['destination']),
            departure_time = self._parse_or_define_time(first_leg.get('departure')),
            arrival_time = self._parse_or_define_time(last_leg.get('arrival'))
        )
        
        self._create_legs(journey, legs_data)
        return journey
    
    def _create_legs(self, journey: Journey, legs_data: list[dict]) -> None:
        for seq, leg_data in enumerate(legs_data):
            if leg_data.get('walking'):
                continue
            
            line = leg_data.get('line', {})
            Leg.objects.create(
                journey = journey,
                origin = self._get_or_create_station(leg_data['origin']),
                destination = self._get_or_create_station(leg_data['destination']),
                departure_time = self._parse_or_define_time(leg_data.get('departure')),
                arrival_time = self._parse_or_define_time(leg_data.get('arrival')),
                train_type = line.get('productName', ''),
                train_number = str(line.get('fahrtNr', '')),
                sequence = seq
            )
    
    def _get_or_create_station(self, data: dict) -> Station:
        station, _ = Station.objects.get_or_create(
            ibnr = data.get("id", ''),
            defaults = {'name': data.get('name', 'Unknown')}
        )
        return station
    
    def _parse_or_define_time(self, time_str: str | None) -> datetime:
        if not time_str:
            return datetime.now()
        return datetime.fromisoformat(time_str.replace('Z', '+00:00'))