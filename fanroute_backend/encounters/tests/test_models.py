from datetime import datetime, timezone

from django.test import TestCase
from django.core.exceptions import ValidationError

from encounters.models import Encounter, EncounterLeg
from football.models import Team, Match
from transport.models import Station, Journey, Leg, Trip


class EncounterModelTestCase(TestCase):
    def setUp(self):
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

        self.station_a = Station.objects.create(name="Station A", ibnr="8000001")
        self.station_b = Station.objects.create(name="Station B", ibnr="8000002")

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

    def test_encounter_reorders_journeys_by_pk(self):
        """journey_a should always have lower pk than journey_b"""
        # Create encounter with higher pk first
        encounter = Encounter(journey_a=self.journey_2, journey_b=self.journey_1)
        encounter.save()

        # Should be reordered
        self.assertEqual(encounter.journey_a, self.journey_1)
        self.assertEqual(encounter.journey_b, self.journey_2)

    def test_encounter_validation_same_journey(self):
        """Creating an encounter with the same journey should raise ValidationError"""
        encounter = Encounter(journey_a=self.journey_1, journey_b=self.journey_1)

        with self.assertRaises(ValidationError):
            encounter.save()

    def test_encounter_allows_multiple_between_same_journeys(self):
        """Two separate encounters between the same journey pair should be allowed"""
        encounter_1 = Encounter.objects.create(
            journey_a=self.journey_1, journey_b=self.journey_2
        )

        # Should not raise an error
        encounter_2 = Encounter.objects.create(
            journey_a=self.journey_1, journey_b=self.journey_2
        )

        self.assertIsNotNone(encounter_1.id)
        self.assertIsNotNone(encounter_2.id)
        self.assertNotEqual(encounter_1.id, encounter_2.id)

    def test_encounter_str_representation(self):
        """Encounter string representation should be meaningful"""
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
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=1,
        )

        encounter = Encounter.objects.create(
            journey_a=self.journey_1, journey_b=self.journey_2
        )

        EncounterLeg.objects.create(
            encounter=encounter, leg_a=leg_1, leg_b=leg_2, sequence=1
        )

        str_repr = str(encounter)
        self.assertIn("Dortmund", str_repr)
        self.assertIn("Stuttgart", str_repr)


class EncounterLegModelTestCase(TestCase):
    def setUp(self):
        self.station_a = Station.objects.create(name="Station A", ibnr="8000001")
        self.station_b = Station.objects.create(name="Station B", ibnr="8000002")
        self.station_c = Station.objects.create(name="Station C", ibnr="8000003")

        self.journey_1 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
        )

        self.journey_2 = Journey.objects.create(
            origin=self.station_a,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )

        self.encounter = Encounter.objects.create(
            journey_a=self.journey_1, journey_b=self.journey_2
        )

        self.leg_1a = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        self.leg_1b = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_b,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=2,
        )

        self.leg_2a = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        self.leg_2b = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_b,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
            train_number="456",
            sequence=2,
        )

    def test_encounter_leg_ordering(self):
        """EncounterLegs should be ordered by sequence"""
        EncounterLeg.objects.create(
            encounter=self.encounter, leg_a=self.leg_1b, leg_b=self.leg_2b, sequence=2
        )

        EncounterLeg.objects.create(
            encounter=self.encounter, leg_a=self.leg_1a, leg_b=self.leg_2a, sequence=1
        )

        legs = list(self.encounter.encounter_legs.all())
        self.assertEqual(len(legs), 2)
        self.assertEqual(legs[0].sequence, 1)
        self.assertEqual(legs[1].sequence, 2)
        self.assertEqual(legs[0].leg_a, self.leg_1a)
        self.assertEqual(legs[1].leg_a, self.leg_1b)

    def test_encounter_leg_str_representation(self):
        """EncounterLeg string representation should be meaningful"""
        encounter_leg = EncounterLeg.objects.create(
            encounter=self.encounter, leg_a=self.leg_1a, leg_b=self.leg_2a, sequence=1
        )

        str_repr = str(encounter_leg)
        self.assertIn("Leg 1", str_repr)
        self.assertIn("Station A", str_repr)
        self.assertIn("Station B", str_repr)
