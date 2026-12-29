from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from encounters.services.route_matcher import FanTripResult, update_fan_trip
from football.models import Match, Team
from transport.models import Trip
from transport.services.railway import UnknownPlacesError
from transport.tests.fake_transitous import FakeTransitous, itinerary


class FanTripMatcherTests(TestCase):
    def setUp(self):
        home = Team.objects.create(name="Bayern", hometown="München")
        away = Team.objects.create(name="Frankfurt", hometown="Frankfurt am Main")
        self.kickoff = datetime(2027, 1, 6, 19, 30, tzinfo=timezone.utc)
        self.match = Match.objects.create(
            external_id=12345, home_team=home, away_team=away, kickoff=self.kickoff
        )
        self.now = datetime(2027, 1, 5, tzinfo=timezone.utc)

    def test_outbound_trip_retains_all_arrivals_in_window(self):
        api = FakeTransitous([
            itinerary(start="2027-01-06T12:00:00Z", end=f"2027-01-06T{hour}:00:00Z",
                      train=f"ICE {hour}")
            for hour in (16, 17, 18)
        ])
        with patch("requests.get", side_effect=api):
            result = update_fan_trip(self.match, Trip.Direction.OUTBOUND, self.now)
        self.assertEqual(result, FanTripResult.UPDATED)
        self.assertEqual(Trip.objects.get(match=self.match).journeys.count(), 3)

    def test_unknown_station_leaves_trip_unsearched(self):
        self.match.away_team.hometown = "Nowhere"
        with patch("requests.get", side_effect=FakeTransitous()):
            with self.assertRaises(UnknownPlacesError):
                update_fan_trip(self.match, Trip.Direction.OUTBOUND, self.now)
        trip = Trip.objects.get(match=self.match)
        self.assertIsNone(trip.searched_at)
        self.assertEqual(trip.journeys.count(), 0)
