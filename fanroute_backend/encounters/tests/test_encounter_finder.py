from datetime import datetime, timezone

from django.test import TestCase

from encounters.models import AwayTrip, Encounter
from encounters.services.encounter_finder import (
    find_encounter_runs,
    find_encounters_for_away_trip,
)
from football.models import Team, Match
from transport.models import Station, Journey, Leg


class FindEncounterRunsTestCase(TestCase):
    def setUp(self):
        self.station_a = Station.objects.create(name="Station A", ibnr="8000001")
        self.station_b = Station.objects.create(name="Station B", ibnr="8000002")
        self.station_c = Station.objects.create(name="Station C", ibnr="8000003")
        self.station_d = Station.objects.create(name="Station D", ibnr="8000004")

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

        runs = find_encounter_runs(self.journey_1, self.journey_2)
        self.assertEqual(len(runs), 0)

    def test_single_shared_leg(self):
        """One shared leg should return one run with one leg pair"""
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

        runs = find_encounter_runs(self.journey_1, self.journey_2)
        self.assertEqual(len(runs), 1)
        self.assertEqual(len(runs[0]), 1)
        self.assertEqual(runs[0][0][0], leg_1)
        self.assertEqual(runs[0][0][1], leg_2)

    def test_consecutive_shared_legs(self):
        """Two consecutive shared legs should return one run with two leg pairs"""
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

        runs = find_encounter_runs(self.journey_1, self.journey_2)
        self.assertEqual(len(runs), 1)
        self.assertEqual(len(runs[0]), 2)
        self.assertEqual(runs[0][0][0], leg_1a)
        self.assertEqual(runs[0][1][0], leg_1b)

    def test_non_consecutive_shared_legs(self):
        """Non-consecutive shared legs should return two separate runs"""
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

        runs = find_encounter_runs(self.journey_1, self.journey_2)
        self.assertEqual(len(runs), 2)
        self.assertEqual(len(runs[0]), 1)  # First run: leg 1
        self.assertEqual(len(runs[1]), 1)  # Second run: leg 3
        self.assertEqual(runs[0][0][0], leg_1a)
        self.assertEqual(runs[1][0][0], leg_1c)


class FindEncountersForAwayTripTestCase(TestCase):
    def setUp(self):
        self.station_a = Station.objects.create(name="Station A", ibnr="8000001")
        self.station_b = Station.objects.create(name="Station B", ibnr="8000002")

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

        self.away_trip_1 = AwayTrip.objects.create(
            match=self.match_1,
            origin="Dortmund",
            destination="München",
        )
        self.away_trip_1.journeys.add(self.journey_1)

        self.away_trip_2 = AwayTrip.objects.create(
            match=self.match_2,
            origin="Stuttgart",
            destination="München",
        )
        self.away_trip_2.journeys.add(self.journey_2)

    def test_multiple_away_trips_on_matchday(self):
        """Should find encounters between AwayTrip and other trips on same matchday"""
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
        self.assertEqual(encounters[0].encounter_legs.count(), 1)

        # Verify the encounter was saved to DB
        self.assertIsNotNone(encounters[0].id)
        self.assertEqual(Encounter.objects.count(), 1)

    def test_no_other_away_trips_on_matchday(self):
        """Should return empty list when no other AwayTrips on that matchday"""
        # Create a match on a different day
        other_match = Match.objects.create(
            external_id=99999,
            home_team=self.home_team,
            away_team=self.away_team_2,
            kickoff=datetime(2025, 3, 20, 15, 30, tzinfo=timezone.utc),  # Different day
        )

        other_trip = AwayTrip.objects.create(
            match=other_match,
            origin="Stuttgart",
            destination="München",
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
