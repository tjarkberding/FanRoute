from datetime import timedelta
from django.db import transaction

from football.models import Match
from transport.models import Journey
from transport.services.railway import RailwayService
from encounters.models import AwayTrip


def find_away_route_for_match(match_id: int) -> list[Journey]:
    match = Match.objects.select_related('home_team', 'away_team').get(id=match_id)
    origin = match.away_team.hometown
    destination = match.home_team.hometown
    kickoff = match.kickoff

    earliest_arrival = kickoff - timedelta(hours=1)
    latest_arrival = kickoff

    railway_service = RailwayService()
    journeys = railway_service.get_or_fetch_journeys(
        origin=origin,
        destination=destination,
        earliest_arrival=earliest_arrival,
        latest_arrival=latest_arrival,
        max_results=3,
    )

    with transaction.atomic():
        away_trip, _ = AwayTrip.objects.get_or_create(
            team=match.away_team.name,
            origin=origin,
            destination=destination,
        )
        away_trip.journeys.set(journeys)

    return journeys
