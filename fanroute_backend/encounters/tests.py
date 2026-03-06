from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

from django.test import TestCase

from encounters.models import AwayTrip
from football.models import Team, Match
from transport.models import Station, Journey
from encounters.services.route_matcher import find_away_routes_for_match


class RouteMatcherTestCase(TestCase):
    def setUp(self):
        self.home_team = Team.objects.create(name="Bayern Munich", hometown="München")
        self.away_team = Team.objects.create(name="Dortmund", hometown="Dortmund")
        self.kickoff = datetime(2025, 3, 15, 15, 30, tzinfo=timezone.utc)
        self.match = Match.objects.create(
            external_id=12345,
            home_team=self.home_team,
            away_team=self.away_team,
            kickoff=self.kickoff,
        )

        self.origin_station = Station.objects.create(
            name="Dortmund Hbf", ibnr="8000001"
        )
        self.dest_station = Station.objects.create(name="München Hbf", ibnr="8000261")

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_find_away_route_with_no_journeys(self, mock_get_journeys):
        mock_get_journeys.return_value = []

        result = find_away_routes_for_match(self.match.id)

        self.assertEqual(result, [])
        self.assertTrue(
            AwayTrip.objects.filter(match=self.match).exists(),
            "AwayTrip should be created even with no journeys",
        )

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_find_away_route_creates_away_trip(self, mock_get_journeys):
        journey1 = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )
        journey2 = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
        )
        journey3 = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 15, 0, tzinfo=timezone.utc),
        )
        mock_get_journeys.return_value = [journey1, journey2, journey3]

        result = find_away_routes_for_match(self.match.id)

        self.assertEqual(len(result), 3)
        away_trip = AwayTrip.objects.get(match=self.match)
        self.assertEqual(away_trip.journeys.count(), 3)

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_find_away_route_returns_latest_arrivals(self, mock_get_journeys):
        journey1 = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )
        journey2 = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
        )
        journey3 = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 15, 0, tzinfo=timezone.utc),
        )
        mock_get_journeys.return_value = [journey3, journey2, journey1]

        result = find_away_routes_for_match(self.match.id)

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].arrival_time.hour, 15)
        self.assertEqual(result[1].arrival_time.hour, 14)
        self.assertEqual(result[2].arrival_time.hour, 13)

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_find_away_route_filters_by_arrival_time(self, mock_get_journeys):
        journey_early = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )
        journey_late = Journey.objects.create(
            origin=self.origin_station,
            destination=self.dest_station,
            departure_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 17, 0, tzinfo=timezone.utc),
        )
        mock_get_journeys.return_value = [journey_early]

        result = find_away_routes_for_match(self.match.id)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].arrival_time.hour, 13)
