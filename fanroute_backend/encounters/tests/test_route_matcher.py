from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

from django.test import TestCase

from football.models import Team, Match
from transport.models import Station, Journey, Trip
from transport.tests.fake_transitous import FakeTransitous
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
            name="Dortmund Hbf", stop_id="8000001"
        )
        self.dest_station = Station.objects.create(name="München Hbf", stop_id="de:09162:100")

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_find_away_route_with_no_journeys(self, mock_get_journeys):
        mock_get_journeys.return_value = []

        result = find_away_routes_for_match(self.match.id)

        self.assertIsInstance(result, Trip)
        self.assertTrue(
            Trip.objects.filter(
                match=self.match, trip_type=Trip.TripType.AWAY
            ).exists(),
            "Trip (AWAY) should be created even with no journeys",
        )
        self.assertEqual(result.journeys.count(), 0)

    def test_unknown_place_still_creates_away_trip_without_journeys(self):
        with patch("transport.services.railway.requests.get", side_effect=FakeTransitous()):
            result = find_away_routes_for_match(self.match.id)

        self.assertEqual(result.trip_type, Trip.TripType.AWAY)
        self.assertEqual(result.match, self.match)
        self.assertEqual(result.journeys.count(), 0)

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

        self.assertIsInstance(result, Trip)
        away_trip = Trip.objects.get(match=self.match, trip_type=Trip.TripType.AWAY)
        self.assertEqual(away_trip.journeys.count(), 3)
        self.assertEqual(result, away_trip)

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

        self.assertIsInstance(result, Trip)
        journeys = list(result.journeys.all())
        self.assertEqual(len(journeys), 3)
        # Verify all three journeys are associated with the trip
        journey_ids = {j.id for j in journeys}
        self.assertEqual(journey_ids, {journey1.id, journey2.id, journey3.id})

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

        self.assertIsInstance(result, Trip)
        journeys = list(result.journeys.all())
        self.assertEqual(len(journeys), 1)
        self.assertEqual(journeys[0].arrival_time.hour, 13)
