from datetime import datetime, timezone

from django.test import TestCase

from transport.models import Station, Journey, Leg


class LegMatchesTestCase(TestCase):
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

        self.base_leg = Leg.objects.create(
            journey=self.journey_1,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_type="ICE",
            train_number="123",
            sequence=1,
        )

    def test_matches_identical_legs(self):
        """Two legs with identical attributes should match"""
        leg_identical = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_type="ICE",
            train_number="123",
            sequence=1,
        )

        self.assertTrue(self.base_leg.matches(leg_identical))

    def test_matches_different_origin(self):
        """Legs with different origin should not match"""
        leg_different_origin = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_c,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_type="ICE",
            train_number="123",
            sequence=1,
        )

        self.assertFalse(self.base_leg.matches(leg_different_origin))

    def test_matches_different_destination(self):
        """Legs with different destination should not match"""
        leg_different_dest = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_c,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_type="ICE",
            train_number="123",
            sequence=1,
        )

        self.assertFalse(self.base_leg.matches(leg_different_dest))

    def test_matches_different_departure_time(self):
        """Legs with different departure time should not match"""
        leg_different_dep = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 30, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_type="ICE",
            train_number="123",
            sequence=1,
        )

        self.assertFalse(self.base_leg.matches(leg_different_dep))

    def test_matches_different_arrival_time(self):
        """Legs with different arrival time should not match"""
        leg_different_arr = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 30, tzinfo=timezone.utc),
            train_type="ICE",
            train_number="123",
            sequence=1,
        )

        self.assertFalse(self.base_leg.matches(leg_different_arr))

    def test_matches_different_train_number(self):
        """Legs with different train number should not match"""
        leg_different_train = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_type="ICE",
            train_number="456",
            sequence=1,
        )

        self.assertFalse(self.base_leg.matches(leg_different_train))

    def test_matches_different_train_type_still_matches(self):
        """Legs with different train_type but same train_number should still match"""
        leg_different_type = Leg.objects.create(
            journey=self.journey_2,
            origin=self.station_a,
            destination=self.station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_type="IC",  # Different type
            train_number="123",  # Same number
            sequence=1,
        )

        self.assertTrue(self.base_leg.matches(leg_different_type))
