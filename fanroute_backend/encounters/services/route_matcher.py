from datetime import datetime, timedelta, timezone
from enum import Enum

from django.db import transaction
from django.utils import timezone as django_timezone

from football.models import Match
from transport.models import Trip
from transport.services.railway import BERLIN_TIME, RailwayService


class FanTripResult(Enum):
    UPDATED = "updated"
    REUSED = "reused"


def reconcile_postponed_matches(season_matches: list[dict], selected_ids: set, now: datetime):
    future = {
        data["id"]: data["kickoff"] for data in season_matches
        if data["id"] not in selected_ids and data["kickoff"] > now
    }
    today = now.astimezone(BERLIN_TIME).date()
    matches = Match.objects.filter(
        external_id__in=future, trips__trip_type=Trip.TripType.AWAY,
        trips__travel_date__gte=today,
    ).distinct()
    for match in matches:
        kickoff = future[match.external_id]
        if match.kickoff == kickoff:
            continue
        travel_date = kickoff.astimezone(BERLIN_TIME).date()
        with transaction.atomic():
            match.kickoff = kickoff
            match.save(update_fields=["kickoff"])
            for trip in match.trips.filter(trip_type=Trip.TripType.AWAY, travel_date__gte=today):
                if trip.travel_date != travel_date:
                    trip.journeys.clear()
                    trip.searched_at = None
                    trip.travel_date = travel_date
                    trip.save(update_fields=["travel_date", "searched_at"])


def update_fan_trip(
    match: Match, direction: Trip.Direction, now: datetime, force: bool = False
) -> FanTripResult:
    travel_date = match.kickoff.astimezone(BERLIN_TIME).date()
    kickoff = match.kickoff.astimezone(timezone.utc)
    if direction == Trip.Direction.OUTBOUND:
        origin, destination = match.away_team.hometown, match.home_team.hometown
        earliest, latest = kickoff - timedelta(hours=4), kickoff
        mode = "arrival"
    else:
        origin, destination = match.home_team.hometown, match.away_team.hometown
        earliest = kickoff + timedelta(hours=2, minutes=30)
        latest = kickoff + timedelta(hours=6, minutes=30)
        mode = "departure"
    trip, _ = Trip.objects.get_or_create(
        trip_type=Trip.TripType.AWAY,
        match=match,
        direction=direction,
        defaults={
            "origin": origin,
            "destination": destination,
            "travel_date": travel_date,
        },
    )
    if (
        not force
        and trip.searched_at is not None
        and trip.searched_at > now - timedelta(hours=24)
        and trip.searched_kickoff == match.kickoff
        and trip.origin == origin
        and trip.destination == destination
    ):
        return FanTripResult.REUSED

    trip.origin = origin
    trip.destination = destination
    trip.travel_date = travel_date
    trip.searched_at = None
    trip.save(update_fields=["origin", "destination", "travel_date", "searched_at"])

    journeys = RailwayService().get_or_fetch_journeys(
        origin=origin,
        destination=destination,
        earliest_time=earliest.astimezone(BERLIN_TIME),
        latest_time=latest.astimezone(BERLIN_TIME),
        mode=mode,
        max_results=30,
        force_refresh=True,
        cache_empty=True,
        cache_stations=True,
    )
    with transaction.atomic():
        trip.journeys.set(journeys)
        trip.searched_at = django_timezone.now()
        trip.searched_kickoff = match.kickoff
        trip.save(update_fields=["searched_at", "searched_kickoff"])
    return FanTripResult.UPDATED
