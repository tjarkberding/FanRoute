from datetime import timedelta
from django.db import transaction

from football.models import Match
from transport.models import Journey, Trip
from transport.services.railway import RailwayService, UnknownPlacesError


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

    earliest_arrival = kickoff - timedelta(hours=3)
    latest_arrival = kickoff

    railway_service = RailwayService()
    try:
        journeys = railway_service.get_or_fetch_journeys(
            origin=origin,
            destination=destination,
            earliest_time=earliest_arrival,
            latest_time=latest_arrival,
            mode="arrival",
            max_results=3,
        )
    except UnknownPlacesError:
        journeys = []

    with transaction.atomic():
        trip, _ = Trip.objects.get_or_create(
            trip_type=Trip.TripType.AWAY,
            match=match,
            defaults={
                "origin": origin,
                "destination": destination,
                "travel_date": kickoff.date(),
            },
        )
        trip.journeys.set(journeys)

    return trip
