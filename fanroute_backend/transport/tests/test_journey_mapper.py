from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from transport.models import Journey, Leg, Station
from transport.services.mapper import JourneyMapper


# ---------------------------------------------------------------------------
# Realistic fixture data based on Transitous API response structure
# ---------------------------------------------------------------------------


def make_leg(
    origin_id="de:06412:10",
    origin_name="Frankfurt(Main)Hbf",
    destination_id="de:09162:100",
    destination_name="München Hbf",
    departure="2026-03-15T15:30:00+01:00",
    arrival="2026-03-15T19:45:00+01:00",
    product_name="ICE",
    fahrt_nr=1234,
    walking=False,
):
    leg = {
        "from": {"stopId": origin_id, "name": origin_name},
        "to": {
            "stopId": destination_id,
            "name": destination_name,
        },
        "startTime": departure,
        "endTime": arrival,
        "tripShortName": f"{product_name} {fahrt_nr}",
        "mode": "WALK" if walking else "HIGHSPEED_RAIL",
    }
    return leg


def make_journey(*legs):
    """Build a journey dict from one or more leg dicts."""
    return {"legs": list(legs)}


SINGLE_LEG_JOURNEY = make_journey(make_leg())

TWO_LEG_JOURNEY = make_journey(
    make_leg(
        destination_id="8000244",
        destination_name="Mannheim Hbf",
        arrival="2026-03-15T16:15:00+01:00",
    ),
    make_leg(
        origin_id="8000244",
        origin_name="Mannheim Hbf",
        departure="2026-03-15T16:30:00+01:00",
    ),
)

JOURNEY_WITH_WALKING_LEG = make_journey(
    make_leg(
        destination_id="8000244",
        destination_name="Mannheim Hbf",
        arrival="2026-03-15T16:15:00+01:00",
    ),
    make_leg(
        origin_id="8000244",
        origin_name="Mannheim Hbf",
        destination_id="8000244",
        destination_name="Mannheim Hbf Platform 3",
        departure="2026-03-15T16:16:00+01:00",
        arrival="2026-03-15T16:18:00+01:00",
        walking=True,
    ),
    make_leg(
        origin_id="8000244",
        origin_name="Mannheim Hbf",
        departure="2026-03-15T16:30:00+01:00",
    ),
)


# ---------------------------------------------------------------------------
# Tests for _parse_or_define_time
# ---------------------------------------------------------------------------


class ParseOrDefineTimeTestCase(TestCase):
    def setUp(self):
        self.mapper = JourneyMapper()

    def test_parse_time_iso_format_with_timezone(self):
        result = self.mapper._parse_or_define_time("2026-03-15T15:30:00+01:00")
        self.assertIsInstance(result, datetime)
        self.assertEqual(result.year, 2026)
        self.assertEqual(result.month, 3)
        self.assertEqual(result.day, 15)
        self.assertEqual(result.hour, 15)
        self.assertEqual(result.minute, 30)
        self.assertIsNotNone(result.tzinfo)

    def test_parse_time_with_z_suffix(self):
        result = self.mapper._parse_or_define_time("2026-03-15T15:30:00Z")
        self.assertIsInstance(result, datetime)
        self.assertEqual(result.year, 2026)
        self.assertEqual(result.hour, 15)
        self.assertIsNotNone(result.tzinfo)

    def test_parse_time_none_returns_now(self):
        fixed_now = datetime(2026, 3, 15, 12, 0, 0)
        with patch("transport.services.mapper.datetime") as mock_dt:
            mock_dt.now.return_value = fixed_now
            mock_dt.fromisoformat.side_effect = datetime.fromisoformat
            result = self.mapper._parse_or_define_time(None)
        self.assertEqual(result, fixed_now)

    def test_parse_time_empty_string_returns_now(self):
        fixed_now = datetime(2026, 3, 15, 12, 0, 0)
        with patch("transport.services.mapper.datetime") as mock_dt:
            mock_dt.now.return_value = fixed_now
            mock_dt.fromisoformat.side_effect = datetime.fromisoformat
            result = self.mapper._parse_or_define_time("")
        self.assertEqual(result, fixed_now)


# ---------------------------------------------------------------------------
# Tests for _get_or_create_station
# ---------------------------------------------------------------------------


class GetOrCreateStationTestCase(TestCase):
    def setUp(self):
        self.mapper = JourneyMapper()

    def test_get_or_create_station_creates_new(self):
        data = {"stopId": "de:06412:10", "name": "Frankfurt(Main)Hbf"}
        station = self.mapper._get_or_create_station(data)

        self.assertEqual(Station.objects.count(), 1)
        self.assertEqual(station.stop_id, "de:06412:10")
        self.assertEqual(station.name, "Frankfurt(Main)Hbf")

    def test_get_or_create_station_returns_existing_by_stop_id(self):
        Station.objects.create(stop_id="de:06412:10", name="Frankfurt(Main)Hbf")

        # Same stop id but different name — should return existing, not create new
        data = {"stopId": "de:06412:10", "name": "Frankfurt Altered Name"}
        station = self.mapper._get_or_create_station(data)

        self.assertEqual(Station.objects.count(), 1)
        self.assertEqual(station.name, "Frankfurt(Main)Hbf")

    def test_get_or_create_station_handles_missing_fields(self):
        station = self.mapper._get_or_create_station({})

        self.assertIsNotNone(station)
        self.assertEqual(station.stop_id, "")
        self.assertEqual(station.name, "Unknown")


# ---------------------------------------------------------------------------
# Tests for _create_legs
# ---------------------------------------------------------------------------


class CreateLegsTestCase(TestCase):
    def setUp(self):
        self.mapper = JourneyMapper()
        origin = Station.objects.create(stop_id="de:06412:10", name="Frankfurt(Main)Hbf")
        destination = Station.objects.create(stop_id="de:09162:100", name="München Hbf")
        self.journey = Journey.objects.create(
            origin=origin,
            destination=destination,
            departure_time=datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 19, 45, tzinfo=timezone.utc),
        )

    def test_create_legs_skips_walking_legs(self):
        legs_data = [make_leg(walking=True)]
        self.mapper._create_legs(self.journey, legs_data)
        self.assertEqual(Leg.objects.count(), 0)

    def test_create_legs_creates_all_non_walking_legs(self):
        legs_data = JOURNEY_WITH_WALKING_LEG["legs"]  # 2 train legs + 1 walking
        self.mapper._create_legs(self.journey, legs_data)
        self.assertEqual(Leg.objects.count(), 2)

    def test_create_legs_sets_sequence_correctly(self):
        legs_data = [
            make_leg(origin_id="A", destination_id="B"),
            make_leg(origin_id="B", destination_id="C"),
            make_leg(origin_id="C", destination_id="D"),
        ]
        self.mapper._create_legs(self.journey, legs_data)

        legs = list(Leg.objects.order_by("sequence"))
        self.assertEqual(legs[0].sequence, 0)
        self.assertEqual(legs[1].sequence, 1)
        self.assertEqual(legs[2].sequence, 2)

    def test_create_legs_extracts_line_info(self):
        legs_data = [make_leg(product_name="ICE", fahrt_nr=9876)]
        self.mapper._create_legs(self.journey, legs_data)

        leg = Leg.objects.first()
        self.assertEqual(leg.train_type, "ICE")
        self.assertEqual(leg.train_number, "9876")

    def test_create_legs_handles_missing_line_data(self):
        leg_data = make_leg()
        del leg_data["tripShortName"]
        self.mapper._create_legs(self.journey, [leg_data])

        leg = Leg.objects.first()
        self.assertEqual(leg.train_type, "")
        self.assertEqual(leg.train_number, "")

    def test_unsplittable_trip_short_name_keeps_leg(self):
        leg_data = make_leg()
        leg_data["tripShortName"] = "S1"
        self.mapper._create_legs(self.journey, [leg_data])
        leg = Leg.objects.get()
        self.assertEqual((leg.train_type, leg.train_number), ("", "S1"))

    def test_platforms_share_parent_stop(self):
        leg_data = make_leg()
        leg_data["from"] = {"stopId": "platform-1", "parentId": "parent", "name": "Station"}
        leg_data["to"] = {"stopId": "platform-2", "parentId": "parent", "name": "Station"}
        self.mapper._create_legs(self.journey, [leg_data])
        leg = Leg.objects.get()
        self.assertEqual(leg.origin_id, leg.destination_id)
        self.assertEqual(leg.origin.stop_id, "parent")


# ---------------------------------------------------------------------------
# Tests for _get_or_create_journey
# ---------------------------------------------------------------------------


class CreateJourneyTestCase(TestCase):
    def setUp(self):
        self.mapper = JourneyMapper()

    def test_create_journey_with_complete_data(self):
        journey = self.mapper._get_or_create_journey(SINGLE_LEG_JOURNEY)

        self.assertIsNotNone(journey)
        self.assertIsInstance(journey, Journey)
        self.assertEqual(Journey.objects.count(), 1)
        self.assertEqual(journey.origin.name, "Frankfurt(Main)Hbf")
        self.assertEqual(journey.destination.name, "München Hbf")

    def test_create_journey_returns_none_for_empty_legs(self):
        result = self.mapper._get_or_create_journey({"legs": []})

        self.assertIsNone(result)
        self.assertEqual(Journey.objects.count(), 0)

    def test_create_journey_returns_none_for_missing_legs_key(self):
        result = self.mapper._get_or_create_journey({})

        self.assertIsNone(result)
        self.assertEqual(Journey.objects.count(), 0)

    def test_create_journey_uses_first_and_last_leg(self):
        journey = self.mapper._get_or_create_journey(TWO_LEG_JOURNEY)

        # Origin comes from the first leg, destination from the last
        self.assertEqual(journey.origin.name, "Frankfurt(Main)Hbf")
        self.assertEqual(journey.destination.name, "München Hbf")

    def test_create_journey_creates_associated_legs(self):
        journey = self.mapper._get_or_create_journey(TWO_LEG_JOURNEY)

        self.assertEqual(journey.legs.count(), 2)

    def test_walking_at_both_ends_does_not_define_journey(self):
        walk = {"mode": "WALK"}
        journey = self.mapper._get_or_create_journey(make_journey(walk, make_leg(), walk))
        leg = journey.legs.get()
        self.assertEqual(journey.origin, leg.origin)
        self.assertEqual(journey.destination, leg.destination)
        self.assertEqual(journey.departure_time, leg.departure_time)
        self.assertEqual(journey.arrival_time, leg.arrival_time)
        self.assertEqual(leg.sequence, 1)

    def test_only_walk_does_not_create_journey(self):
        self.assertIsNone(self.mapper._get_or_create_journey(make_journey({"mode": "WALK"})))
        self.assertEqual(Journey.objects.count(), 0)


# ---------------------------------------------------------------------------
# Tests for create_journeys (public entry point)
# ---------------------------------------------------------------------------


class CreateJourneysTestCase(TestCase):
    def setUp(self):
        self.mapper = JourneyMapper()

    def test_existing_multileg_journey_gets_stops_on_matching_legs(self):
        first = make_leg(destination_id="B", arrival="2026-03-15T16:15:00+01:00")
        second = make_leg(origin_id="B", departure="2026-03-15T16:30:00+01:00")
        data = make_journey(first, {"mode": "WALK"}, second)
        original = self.mapper.create_journeys([data])[0]
        first["intermediateStops"] = [
            {"stopId": "A1", "scheduledArrival": "2026-03-15T16:00:00+01:00"}
        ]
        second["intermediateStops"] = [
            {"stopId": "B1", "scheduledDeparture": "2026-03-15T17:00:00+01:00"}
        ]
        refreshed = self.mapper.create_journeys([data])[0]
        self.assertEqual(original.pk, refreshed.pk)
        legs = list(refreshed.legs.all())
        self.assertEqual([leg.stops.get().station.stop_id for leg in legs], ["A1", "B1"])
        self.assertTrue(all(leg.stops_loaded for leg in legs))

    def test_create_journeys_from_multiple_api_journeys(self):
        api_data = [SINGLE_LEG_JOURNEY, TWO_LEG_JOURNEY]
        journeys = self.mapper.create_journeys(api_data)

        self.assertEqual(len(journeys), 2)
        self.assertEqual(Journey.objects.count(), 2)

    def test_create_journeys_skips_invalid_data(self):
        api_data = [
            SINGLE_LEG_JOURNEY,
            {},  # no legs key
            {"legs": []},  # empty legs
            TWO_LEG_JOURNEY,
        ]
        journeys = self.mapper.create_journeys(api_data)

        self.assertEqual(len(journeys), 2)
        self.assertEqual(Journey.objects.count(), 2)

    def test_create_journeys_returns_empty_for_empty_input(self):
        journeys = self.mapper.create_journeys([])

        self.assertEqual(journeys, [])
        self.assertEqual(Journey.objects.count(), 0)

    def test_create_journeys_returns_list_of_journey_objects(self):
        journeys = self.mapper.create_journeys([SINGLE_LEG_JOURNEY])

        self.assertIsInstance(journeys, list)
        self.assertIsInstance(journeys[0], Journey)
