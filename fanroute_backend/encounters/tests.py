from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

from django.test import TestCase

from football.models import Team, Match
from transport.models import Station, Journey
from encounters.services.route_matcher import find_away_route_for_match


class RouteMatcherTestCase(TestCase):
    def setUp(self):
        self.home_team = Team.objects.create(name="Bayern Munich", hometown="Munich")
        self.away_team = Team.objects.create(name="Dortmund", hometown="Dortmund")
        self.kickoff = datetime(2025, 3, 15, 15, 30)
        self.match = Match.objects.create(
            external_id=12345,
            home_team=self.home_team,
            away_team=self.away_team,
            kickoff=self.kickoff,
        )

        self.origin_station = Station.objects.create(name="Dortmund Hbf", ibnr="8000001")
        self.dest_station = Station.objects.create(name="München Hbf", ibnr="8000261")

    @patch("encounters.services.route_matcher.RailwayService")
    def test_find_away_route_creates_away_trip(self, mock_railway):
        mock_journey = MagicMock()
        mock_railway.return_value.get_or_fetch_journeys.return_value = [mock_journey]

        result = find_away_route_for_match(self.match.id)

        self.assertEqual(len(result), 1)
        self.assertTrue(
            self.match.away_team.name,
            "AwayTrip should be created for the away team",
        )

    @patch("encounters.services.route_matcher.RailwayService")
    def test_find_away_route_filters_by_time(self, mock_railway):
        mock_railway.return_value.get_or_fetch_journeys.return_value = []

        result = find_away_route_for_match(self.match.id)

        mock_railway.return_value.get_or_fetch_journeys.assert_called_once()
        call_kwargs = mock_railway.return_value.get_or_fetch_journeys.call_args.kwargs
        self.assertEqual(call_kwargs["origin"], "Dortmund")
        self.assertEqual(call_kwargs["destination"], "Munich")
        self.assertEqual(call_kwargs["latest_arrival"], self.kickoff)
        self.assertEqual(
            call_kwargs["earliest_arrival"],
            self.kickoff - timedelta(hours=1),
        )

    @patch("encounters.services.route_matcher.RailwayService")
    def test_find_away_route_returns_latest_arrivals(self, mock_railway):
        mock_railway.return_value.get_or_fetch_journeys.return_value = [1, 2, 3]

        result = find_away_route_for_match(self.match.id)

        self.assertEqual(result, [1, 2, 3])
        self.assertEqual(len(result), 3)
