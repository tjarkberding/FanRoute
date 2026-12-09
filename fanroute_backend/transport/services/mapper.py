from datetime import datetime
from transport.models import Station, Journey, Leg
from transport.services.station_identity import station_key

class JourneyMapper:
    
    def create_journeys(
        self,
        api_journeys: list[dict],
        search_origin_id: str = "",
        search_destination_id: str = "",
    ) -> list[Journey]:
        search = {
            "search_origin_id": search_origin_id,
            "search_destination_id": search_destination_id,
        }
        journeys = {}
        for data in api_journeys:
            if journey := self._create_journey(data, search):
                journeys[journey.pk] = journey
        return list(journeys.values())

    def _create_journey(self, data: dict, search: dict[str, str] | None = None) -> Journey | None:
        """Save one API itinerary, or return the Journey already saved for the same search."""
        legs_data = data.get('legs', [])
        transit_legs = [leg for leg in legs_data if leg.get('mode') != 'WALK']
        if not transit_legs:
            return None

        legs = [Leg(**self._leg_fields(leg)) for leg in transit_legs]
        fields = {
            'origin': legs[0].origin,
            'destination': legs[-1].destination,
            'departure_time': legs[0].departure_time,
            'arrival_time': legs[-1].arrival_time,
            'search_origin_id': '',
            'search_destination_id': '',
            **(search or {}),
        }
        if saved := self._find_saved_journey(fields, legs):
            return saved

        journey = Journey.objects.create(**fields)
        self._create_legs(journey, legs_data)
        return journey

    def _find_saved_journey(self, fields: dict, legs: list[Leg]) -> Journey | None:
        for journey in Journey.objects.filter(**fields).order_by('pk'):
            saved_legs = list(journey.legs.order_by('sequence', 'pk'))
            if len(saved_legs) == len(legs) and all(map(Leg.matches, saved_legs, legs)):
                return journey
        return None

    def _create_legs(self, journey: Journey, legs_data: list[dict]) -> None:
        for seq, leg_data in enumerate(legs_data):
            if leg_data.get('mode') != 'WALK':
                Leg.objects.create(journey=journey, sequence=seq, **self._leg_fields(leg_data))

    def _leg_fields(self, leg_data: dict) -> dict:
        parts = (leg_data.get('tripShortName') or '').split(maxsplit=1)
        train_type, train_number = parts if len(parts) == 2 else ('', parts[0] if parts else '')
        return {
            'origin': self._get_or_create_station(leg_data['from']),
            'destination': self._get_or_create_station(leg_data['to']),
            'departure_time': self._parse_or_define_time(leg_data.get('startTime')),
            'arrival_time': self._parse_or_define_time(leg_data.get('endTime')),
            'train_type': train_type,
            'train_number': train_number,
        }

    def _get_or_create_station(self, data: dict) -> Station:
        station, _ = Station.objects.get_or_create(
            stop_id = station_key(data.get('stopId', ''), data.get('parentId')),
            defaults = {'name': data.get('name', 'Unknown')}
        )
        return station
    
    def _parse_or_define_time(self, time_str: str | None) -> datetime:
        if not time_str:
            return datetime.now()
        return datetime.fromisoformat(time_str.replace('Z', '+00:00'))