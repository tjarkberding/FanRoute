from datetime import datetime, timedelta, timezone
from django.db import transaction
from django.utils import timezone as django_timezone

from football.models import Match
from transport.models import Trip
from transport.services.railway import BERLIN_TIME, RailwayService, UnknownPlacesError


def update_fan_trip(match: Match, direction: str, now: datetime, force: bool = False) -> str:
    outbound = direction == Trip.Direction.OUTBOUND
    origin = match.away_team.hometown if outbound else match.home_team.hometown
    destination = match.home_team.hometown if outbound else match.away_team.hometown
    trip, _ = Trip.objects.get_or_create(
        trip_type=Trip.TripType.AWAY,
        match=match,
        direction=direction,
        defaults={
            "origin": origin,
            "destination": destination,
            "travel_date": match.kickoff.astimezone(BERLIN_TIME).date(),
        },
    )
    travel_date = match.kickoff.astimezone(BERLIN_TIME).date()
    if (
        not force
        and trip.searched_at is not None
        and trip.searched_at > now - timedelta(hours=24)
        and trip.searched_kickoff == match.kickoff
        and trip.origin == origin
        and trip.destination == destination
    ):
        return "reused"

    trip.origin = origin
    trip.destination = destination
    trip.travel_date = travel_date
    trip.searched_at = None
    trip.save(update_fields=["origin", "destination", "travel_date", "searched_at"])

    kickoff = match.kickoff.astimezone(timezone.utc)
    earliest = kickoff - timedelta(hours=4) if outbound else (
        kickoff + timedelta(hours=2, minutes=30)
    )
    latest = kickoff if outbound else kickoff + timedelta(hours=6, minutes=30)
    journeys = RailwayService().get_or_fetch_journeys(
        origin=origin,
        destination=destination,
        earliest_time=earliest.astimezone(BERLIN_TIME),
        latest_time=latest.astimezone(BERLIN_TIME),
        mode="arrival" if outbound else "departure",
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
    return "updated"


def find_away_routes_for_match(match_id: int) -> Trip:
    """
    Find journey options for an away team traveling to a match.
    Creates a Trip with type=AWAY and associates journeys.

    Returns:
        Trip object with associated journeys
    """
    match = Match.objects.select_related("home_team", "away_team").get(id=match_id)
    origin = match.away_team.hometown
    destination = match.home_team.hometown
    kickoff = match.kickoff

    earliest_arrival = kickoff - timedelta(hours=4)
    latest_arrival = kickoff

    railway_service = RailwayService()
    try:
        journeys = railway_service.get_or_fetch_journeys(
            origin=origin,
            destination=destination,
            earliest_time=earliest_arrival,
            latest_time=latest_arrival,
            mode="arrival",
            max_results=30,
        )
    except UnknownPlacesError:
        journeys = []

    with transaction.atomic():
        trip, _ = Trip.objects.get_or_create(
            trip_type=Trip.TripType.AWAY,
            match=match,
            direction=Trip.Direction.OUTBOUND,
            defaults={
                "origin": origin,
                "destination": destination,
                "travel_date": kickoff.astimezone(BERLIN_TIME).date(),
            },
        )
        trip.journeys.set(journeys)
        trip.searched_at = None
        trip.save(update_fields=["searched_at"])

    return trip
