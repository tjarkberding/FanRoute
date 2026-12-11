from datetime import datetime, timezone

from django.test import TestCase
from django.core.exceptions import ValidationError

from transport.models import Trip, Station, Journey
from football.models import Team, Match


class TripModelTestCase(TestCase):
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

    def test_away_trip_requires_match(self):
        """Trip(trip_type=AWAY) without a match raises ValidationError"""
        trip = Trip(
            trip_type=Trip.TripType.AWAY,
            origin="Dortmund",
            destination="München",
            travel_date=self.kickoff.date(),
        )

        with self.assertRaises(ValidationError):
            trip.save()

    def test_away_trip_with_match_valid(self):
        """Trip(trip_type=AWAY, match=...) saves successfully"""
        trip = Trip(
            trip_type=Trip.TripType.AWAY,
            match=self.match,
            origin="Dortmund",
            destination="München",
            travel_date=self.kickoff.date(),
        )

        trip.save()
        self.assertIsNotNone(trip.id)
        self.assertEqual(trip.match, self.match)

    def test_user_trip_without_match_valid(self):
        """Trip(trip_type=USER) without match saves successfully"""
        trip = Trip(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="Hamburg",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        trip.save()
        self.assertIsNotNone(trip.id)
        self.assertIsNone(trip.match)

    def test_user_trip_with_match_valid(self):
        """Trip(trip_type=USER, match=...) also saves (match is optional for USER)"""
        trip = Trip(
            trip_type=Trip.TripType.USER,
            match=self.match,
            origin="Berlin",
            destination="München",
            travel_date=self.kickoff.date(),
        )

        trip.save()
        self.assertIsNotNone(trip.id)
        self.assertEqual(trip.match, self.match)

    def test_team_property_returns_away_team_for_away_trip(self):
        """trip.team returns match.away_team for AWAY trips"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match,
            origin="Dortmund",
            destination="München",
            travel_date=self.kickoff.date(),
        )

        self.assertEqual(trip.team, self.away_team)

    def test_team_property_returns_none_for_user_trip(self):
        """trip.team returns None for USER trips"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="Hamburg",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        self.assertIsNone(trip.team)

    def test_str_away_trip_shows_team_name(self):
        """String representation for AWAY trip includes team name"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match,
            origin="Dortmund",
            destination="München",
            travel_date=self.kickoff.date(),
        )

        str_repr = str(trip)
        self.assertIn("Dortmund", str_repr)
        self.assertIn("München", str_repr)

    def test_str_user_trip_shows_user_label(self):
        """String representation for USER trip shows 'User:' prefix"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="Hamburg",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        str_repr = str(trip)
        self.assertIn("User:", str_repr)
        self.assertIn("Berlin", str_repr)
        self.assertIn("Hamburg", str_repr)

    def test_trip_can_have_multiple_journeys(self):
        """A Trip can be associated with multiple Journey objects"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        station_a = Station.objects.create(name="Berlin Hbf", stop_id="8000001")
        station_b = Station.objects.create(name="München Hbf", stop_id="de:09162:100")

        journey1 = Journey.objects.create(
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 4, 1, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 4, 1, 14, 0, tzinfo=timezone.utc),
        )

        journey2 = Journey.objects.create(
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 4, 1, 12, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 4, 1, 16, 0, tzinfo=timezone.utc),
        )

        trip.journeys.add(journey1, journey2)

        self.assertEqual(trip.journeys.count(), 2)
        self.assertIn(journey1, trip.journeys.all())
        self.assertIn(journey2, trip.journeys.all())
