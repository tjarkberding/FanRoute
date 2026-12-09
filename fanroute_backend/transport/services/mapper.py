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
        transit_legs = [leg for leg in legs_data if leg.get('mode') != 'WALK']
        if not transit_legs:
            return None
        
        first_leg = transit_legs[0]
        last_leg = transit_legs[-1]
        
        journey = Journey.objects.create(
            origin = self._get_or_create_station(first_leg['from']),
            destination = self._get_or_create_station(last_leg['to']),
            departure_time = self._parse_or_define_time(first_leg.get('startTime')),
            arrival_time = self._parse_or_define_time(last_leg.get('endTime'))
        )
        
        self._create_legs(journey, legs_data)
        return journey
    
    def _create_legs(self, journey: Journey, legs_data: list[dict]) -> None:
        for seq, leg_data in enumerate(legs_data):
            if leg_data.get('mode') == 'WALK':
                continue
            
            parts = (leg_data.get('tripShortName') or '').split(maxsplit=1)
            train_type, train_number = parts if len(parts) == 2 else ('', parts[0] if parts else '')
            Leg.objects.create(
                journey = journey,
                origin = self._get_or_create_station(leg_data['from']),
                destination = self._get_or_create_station(leg_data['to']),
                departure_time = self._parse_or_define_time(leg_data.get('startTime')),
                arrival_time = self._parse_or_define_time(leg_data.get('endTime')),
                train_type = train_type,
                train_number = train_number,
                sequence = seq
            )
    
    def _get_or_create_station(self, data: dict) -> Station:
        station, _ = Station.objects.get_or_create(
            stop_id = data.get('parentId') or data.get('stopId', ''),
            defaults = {'name': data.get('name', 'Unknown')}
        )
        return station
    
    def _parse_or_define_time(self, time_str: str | None) -> datetime:
        if not time_str:
            return datetime.now()
        return datetime.fromisoformat(time_str.replace('Z', '+00:00'))