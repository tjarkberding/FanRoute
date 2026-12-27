from datetime import datetime, timezone

from django.test import TestCase

from encounters.services.encounter_finder import (
    find_encounter_stretches,
    find_encounters_for_away_trip,
    find_encounters_for_trip,
)
from football.models import Team, Match
from transport.models import Station, Journey, Leg, Trip


class FindEncounterStretchesTestCase(TestCase):
    def setUp(self):
        self.station_a = Station.objects.create(name="Station A", stop_id="8000001")
        self.station_b = Station.objects.create(name="Station B", stop_id="8000002")
        self.station_c = Station.objects.create(name="Station C", stop_id="8000003")
        self.station_d = Station.objects.create(name="Station D", stop_id="8000004")

        self.journey_1 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_d,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )

        self.journey_2 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_d,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
        )

    def test_no_shared_legs(self):
        """Two journeys with no shared legs should return empty list"""
        leg_1 = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_2 = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_c,
            destination=self.station_d,
            departure_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=1,
        )

        stretches = find_encounter_stretches(self.journey_1, self.journey_2)
        self.assertEqual(len(stretches), 0)

    def test_single_shared_leg(self):
        """One shared Leg should return one stretch with one Leg pair."""
        leg_1 = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_2 = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        stretches = find_encounter_stretches(self.journey_1, self.journey_2)
        self.assertEqual(len(stretches), 1)
        self.assertEqual(len(stretches[0]), 1)
        self.assertEqual(stretches[0][0][0], leg_1)
        self.assertEqual(stretches[0][0][1], leg_2)

    def test_consecutive_shared_legs(self):
        """Two consecutive shared Legs should return one stretch with two Leg pairs."""
        # Journey 1: A -> B -> C
        leg_1a = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_1b = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_b,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=2,
        )

        # Journey 2: A -> B -> C (same times and trains)
        leg_2a = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_2b = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_b,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=2,
        )

        stretches = find_encounter_stretches(self.journey_1, self.journey_2)
        self.assertEqual(len(stretches), 1)
        self.assertEqual(len(stretches[0]), 2)
        self.assertEqual(stretches[0][0][0], leg_1a)
        self.assertEqual(stretches[0][1][0], leg_1b)

    def test_non_consecutive_shared_legs(self):
        """Non-consecutive shared Legs should return two separate stretches."""
        # Journey 1: A -> B -> C -> D (legs 1 and 3 match)
        leg_1a = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_1b = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_b,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            train_number="999",  # Different train
            sequence=2,
        )

        leg_1c = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_c,
            destination=self.station_d,
            departure_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=3,
        )

        # Journey 2: A -> B -> C -> D (legs 1 and 3 match)
        leg_2a = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_2b = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_b,
            destination=self.station_c,
            departure_time=datetime(
                2025, 3, 15, 11, 30, tzinfo=timezone.utc
            ),  # Different time
            arrival_time=datetime(2025, 3, 15, 12, 30, tzinfo=timezone.utc),
            train_number="888",
            sequence=2,
        )

        leg_2c = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_c,
            destination=self.station_d,
            departure_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=3,
        )

        stretches = find_encounter_stretches(self.journey_1, self.journey_2)
        self.assertEqual(len(stretches), 2)
        self.assertEqual(len(stretches[0]), 1)  # First stretch: Leg 1
        self.assertEqual(len(stretches[1]), 1)  # Second stretch: Leg 3
        self.assertEqual(stretches[0][0][0], leg_1a)
        self.assertEqual(stretches[1][0][0], leg_1c)


class FindEncountersForAwayTripTestCase(TestCase):
    def setUp(self):
        self.station_a = Station.objects.create(name="Station A", stop_id="8000001")
        self.station_b = Station.objects.create(name="Station B", stop_id="8000002")

        self.home_team = Team.objects.create(name="Bayern Munich", hometown="München")
        self.away_team_1 = Team.objects.create(name="Dortmund", hometown="Dortmund")
        self.away_team_2 = Team.objects.create(name="Stuttgart", hometown="Stuttgart")

        self.kickoff = datetime(2025, 3, 15, 15, 30, tzinfo=timezone.utc)

        self.match_1 = Match.objects.create(
            external_id=12345,
            home_team=self.home_team,
            away_team=self.away_team_1,
            kickoff=self.kickoff,
        )

        self.match_2 = Match.objects.create(
            external_id=12346,
            home_team=self.home_team,
            away_team=self.away_team_2,
            kickoff=self.kickoff,
        )

        self.journey_1 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
        )

        self.journey_2 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )

        self.away_trip_1 = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match_1,
            origin="Dortmund",
            destination="München",
            travel_date=self.kickoff.date(),
        )
        self.away_trip_1.journeys.add(self.journey_1)

        self.away_trip_2 = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match_2,
            origin="Stuttgart",
            destination="München",
            travel_date=self.kickoff.date(),
        )
        self.away_trip_2.journeys.add(self.journey_2)

    def test_multiple_away_trips_on_matchday(self):
        """Should find encounters between Trip and other trips on same matchday"""
        # Create matching legs
        leg_1 = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_2 = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        encounters = find_encounters_for_away_trip(self.away_trip_1.id)

        self.assertEqual(len(encounters), 1)
        self.assertEqual(encounters[0]["legs"], [leg_1])
        self.assertEqual(encounters[0]["other_trip"], self.away_trip_2)

    def test_no_other_away_trips_on_matchday(self):
        """Should return empty list when no other Trips on that matchday"""
        # Create a match on a different day
        other_match = Match.objects.create(
            external_id=99999,
            home_team=self.home_team,
            away_team=self.away_team_2,
            kickoff=datetime(2025, 3, 20, 15, 30, tzinfo=timezone.utc),  # Different day
        )

        other_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=other_match,
            origin="Stuttgart",
            destination="München",
            travel_date=other_match.kickoff.date(),
        )
        other_trip.journeys.add(self.journey_2)

        # Delete away_trip_2 so only away_trip_1 is on 2025-03-15
        self.away_trip_2.delete()

        encounters = find_encounters_for_away_trip(self.away_trip_1.id)
        self.assertEqual(len(encounters), 0)

    def test_no_encounters_with_non_matching_legs(self):
        """Should return empty list when legs don't match"""
        leg_1 = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_2 = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(
                2025, 3, 15, 11, 0, tzinfo=timezone.utc
            ),  # Different time
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            train_number="456",  # Different train
            sequence=1,
        )

        encounters = find_encounters_for_away_trip(self.away_trip_1.id)
        self.assertEqual(len(encounters), 0)


class FindEncountersForTripTestCase(TestCase):
    """Tests for the new find_encounters_for_trip function that works with USER trips"""

    def setUp(self):
        self.station_a = Station.objects.create(name="Station A", stop_id="8000001")
        self.station_b = Station.objects.create(name="Station B", stop_id="8000002")

        self.home_team = Team.objects.create(name="Bayern Munich", hometown="München")
        self.away_team_1 = Team.objects.create(name="Dortmund", hometown="Dortmund")
        self.away_team_2 = Team.objects.create(name="Stuttgart", hometown="Stuttgart")

        self.kickoff = datetime(2025, 3, 15, 15, 30, tzinfo=timezone.utc)
        self.travel_date = self.kickoff.date()

        self.match_1 = Match.objects.create(
            external_id=12345,
            home_team=self.home_team,
            away_team=self.away_team_1,
            kickoff=self.kickoff,
        )

        self.match_2 = Match.objects.create(
            external_id=12346,
            home_team=self.home_team,
            away_team=self.away_team_2,
            kickoff=self.kickoff,
        )

        self.journey_1 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
        )

        self.journey_2 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )

    def test_user_trip_finds_encounters_with_away_trips(self):
        """USER trip finds encounters with AWAY trips on same date"""
        # Create a USER trip
        user_trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=self.travel_date,
        )
        user_trip.journeys.add(self.journey_1)

        # Create an AWAY trip
        away_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match_1,
            origin="Dortmund",
            destination="München",
            travel_date=self.travel_date,
        )
        away_trip.journeys.add(self.journey_2)

        # Create matching legs
        leg_1 = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        leg_2 = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        encounters = find_encounters_for_trip(user_trip.id)

        self.assertEqual(len(encounters), 1)
        self.assertEqual(encounters[0]["legs"], [leg_1])
        self.assertEqual(encounters[0]["other_trip"], away_trip)

    def test_user_trip_ignores_other_user_trips(self):
        """USER trip does NOT find encounters with other USER trips"""
        # Create two USER trips
        user_trip_1 = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=self.travel_date,
        )
        user_trip_1.journeys.add(self.journey_1)

        user_trip_2 = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Hamburg",
            destination="München",
            travel_date=self.travel_date,
        )
        user_trip_2.journeys.add(self.journey_2)

        # Create matching legs
        Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        encounters = find_encounters_for_trip(user_trip_1.id)

        # Should find NO encounters (USER trips don't match with each other)
        self.assertEqual(len(encounters), 0)

    def test_away_trip_finds_encounters_with_other_away_trips(self):
        """AWAY trip finds encounters with other AWAY trips via find_encounters_for_trip"""
        away_trip_1 = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match_1,
            origin="Dortmund",
            destination="München",
            travel_date=self.travel_date,
        )
        away_trip_1.journeys.add(self.journey_1)

        away_trip_2 = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match_2,
            origin="Stuttgart",
            destination="München",
            travel_date=self.travel_date,
        )
        away_trip_2.journeys.add(self.journey_2)

        # Create matching legs
        Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        encounters = find_encounters_for_trip(away_trip_1.id)

        self.assertEqual(len(encounters), 1)
        self.assertEqual(len(encounters[0]["legs"]), 1)

    def test_no_encounters_when_travel_dates_are_more_than_one_day_apart(self):
        """Trips more than one day apart have no encounters"""
        user_trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=self.travel_date,
        )
        user_trip.journeys.add(self.journey_1)

        # AWAY trip more than one day away
        different_kickoff = datetime(2025, 3, 20, 15, 30, tzinfo=timezone.utc)
        different_match = Match.objects.create(
            external_id=99999,
            home_team=self.home_team,
            away_team=self.away_team_1,
            kickoff=different_kickoff,
        )

        away_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=different_match,
            origin="Dortmund",
            destination="München",
            travel_date=different_kickoff.date(),
        )
        away_trip.journeys.add(self.journey_2)

        # Create matching legs (but on trips more than one day apart)
        Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        encounters = find_encounters_for_trip(user_trip.id)

        # No encounters due to different travel dates
        self.assertEqual(len(encounters), 0)

    def test_trip_does_not_encounter_itself(self):
        """A trip is excluded from its own encounter search"""
        away_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=self.match_1,
            origin="Dortmund",
            destination="München",
            travel_date=self.travel_date,
        )
        away_trip.journeys.add(self.journey_1)

        Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        encounters = find_encounters_for_trip(away_trip.id)

        # Should not encounter itself
        self.assertEqual(len(encounters), 0)
