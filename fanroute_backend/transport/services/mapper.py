from datetime import datetime
from django.db import transaction

from transport.models import Station, Journey, Leg, LegStop
from transport.services.duplicate_trains import without_duplicate_trains
from transport.services.station_identity import station_key


def intermediate_stops(
    leg_data: dict,
) -> list[tuple[dict, datetime | None, datetime | None]] | None:
    """Validate and parse the optional Transitous intermediate stop list."""
    if "intermediateStops" not in leg_data:
        return None
    stops = leg_data["intermediateStops"]
    if not isinstance(stops, list):
        raise ValueError("Invalid intermediate stops")
    result: list[tuple[dict, datetime | None, datetime | None]] = []
    for stop in stops:
        if not isinstance(stop, dict):
            raise ValueError("Invalid intermediate stop")
        if "stopId" in stop and not isinstance(stop["stopId"], str):
            raise ValueError("Invalid intermediate stop id")
        if stop.get("parentId") is not None and not isinstance(stop["parentId"], str):
            raise ValueError("Invalid intermediate stop parent id")
        if not (stop.get("stopId") or stop.get("parentId")):
            raise ValueError("Missing intermediate stop station id")
        if "name" in stop and not isinstance(stop["name"], str):
            raise ValueError("Invalid intermediate stop name")
        times: list[datetime | None] = []
        for scheduled, actual in (
            ("scheduledArrival", "arrival"), ("scheduledDeparture", "departure")
        ):
            parsed_times: list[datetime | None] = []
            for key in (scheduled, actual):
                value = stop.get(key)
                if value is None:
                    parsed_times.append(None)
                    continue
                if not isinstance(value, str):
                    raise ValueError("Invalid intermediate stop time")
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise ValueError("Invalid intermediate stop time") from exc
                if parsed.utcoffset() is None:
                    raise ValueError("Intermediate stop time has no timezone")
                parsed_times.append(parsed)
            times.append(parsed_times[0] or parsed_times[1])
        result.append((stop, times[0], times[1]))
    return result


class JourneyMapper:

    @transaction.atomic
    def create_journeys(self, api_journeys: list[dict]) -> list[Journey]:
        journeys = {}
        for data in without_duplicate_trains(api_journeys):
            if journey := self._get_or_create_journey(data):
                journeys[journey.pk] = journey
        return list(journeys.values())

    def _get_or_create_journey(self, data: dict) -> Journey | None:
        """Save one API itinerary, or return the Journey already saved for it."""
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
        }
        if saved := self._find_saved_journey(fields, legs):
            saved_legs = saved.legs.order_by('sequence', 'pk')
            for leg, leg_data in zip(saved_legs, transit_legs, strict=True):
                self._save_stops(leg, leg_data)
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
                leg = Leg.objects.create(
                    journey=journey, sequence=seq, **self._leg_fields(leg_data)
                )
                self._save_stops(leg, leg_data)

    def _save_stops(self, leg: Leg, leg_data: dict) -> None:
        stops = intermediate_stops(leg_data)
        if stops is None:
            return
        leg.stops.all().delete()
        for sequence, (data, arrival, departure) in enumerate(stops):
            LegStop.objects.create(
                leg=leg, station=self._get_or_create_station(data), sequence=sequence,
                arrival_time=arrival, departure_time=departure,
            )
        leg.stops_loaded = True
        leg.save(update_fields=["stops_loaded"])

    def _leg_fields(self, leg_data: dict) -> dict:
        parts = (leg_data.get('tripShortName') or '').split(maxsplit=1)
        train_type, train_number = parts if len(parts) == 2 else ('', parts[0] if parts else '')
        return {
            'origin': self._get_or_create_station(leg_data['from']),
            'destination': self._get_or_create_station(leg_data['to']),
            # Scheduled times, so that a delay does not make it a different Leg.
            'departure_time': self._parse_or_define_time(
                leg_data.get('scheduledStartTime') or leg_data.get('startTime')
            ),
            'arrival_time': self._parse_or_define_time(
                leg_data.get('scheduledEndTime') or leg_data.get('endTime')
            ),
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