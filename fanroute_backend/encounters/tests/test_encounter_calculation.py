from datetime import datetime, timedelta, timezone
from io import StringIO

from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from encounters.management.commands.find_encounters import Command

from encounters.services.encounter_finder import (
    find_encounter_stretches,
    find_encounters_for_trip,
)
from football.models import Match, Team
from transport.models import Journey, Leg, Station, Trip


class EncounterCalculationTests(TestCase):
    def setUp(self):
        self.start = datetime(2025, 3, 15, 10, tzinfo=timezone.utc)
        self.stations = [
            Station.objects.create(name=letter, stop_id=str(index))
            for index, letter in enumerate("ABCDEFGX")
        ]
        home = Team.objects.create(name="Home", hometown="Home")
        away = Team.objects.create(name="Away", hometown="Away")
        match = Match.objects.create(
            external_id=1, home_team=home, away_team=away, kickoff=self.start
        )
        self.user = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="A",
            destination="G",
            travel_date=self.start.date(),
        )
        self.fans = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            origin="A",
            destination="G",
            travel_date=self.start.date(),
            match=match,
        )

    def journey(self, symbols, train_type="RE"):
        journey = Journey.objects.create(
            origin=self.stations[0],
            destination=self.stations[-1],
            departure_time=self.start,
            arrival_time=self.start + timedelta(hours=8),
        )
        for sequence, symbol in enumerate(symbols):
            index = "ABCDEFGX".index(symbol)
            Leg.objects.create(
                journey=journey,
                origin=self.stations[index],
                destination=self.stations[(index + 1) % len(self.stations)],
                departure_time=self.start + timedelta(minutes=index * 30),
                arrival_time=self.start + timedelta(minutes=index * 30 + 20),
                train_number=symbol,
                train_type=train_type,
                sequence=sequence,
            )
        return journey

    def test_intersection_closure_and_distinct_option_coverage(self):
        user = self.journey("ABCDE")
        duplicate_user = self.journey("ABCDE")
        additional_user = self.journey("BCD")
        empty_user = self.journey("")
        duplicate_empty_user = self.journey("")
        first = self.journey("ABCD")
        duplicate_first = self.journey("ABCD", train_type="ICE")
        second = self.journey("BCDE")
        unrelated = self.journey("X")
        empty = self.journey("")
        duplicate_empty = self.journey("")
        self.user.journeys.add(
            user, duplicate_user, additional_user, empty_user, duplicate_empty_user
        )
        self.fans.journeys.add(
            first, duplicate_first, second, unrelated, empty, duplicate_empty
        )

        with CaptureQueriesContext(connection) as queries:
            results = find_encounters_for_trip(self.user.pk)
        self.assertTrue(
            all(
                query["sql"].lstrip().upper().startswith("SELECT")
                for query in queries.captured_queries
            )
        )
        self.assertEqual(find_encounters_for_trip(self.user.pk), results)
        by_stretch = {
            "".join(leg.train_number for leg in result["legs"]): result
            for result in results
        }
        self.assertEqual(set(by_stretch), {"ABCD", "BCD", "BCDE"})
        self.assertEqual(by_stretch["BCD"]["coverage"], {"included": 2, "total": 4})
        self.assertEqual(by_stretch["BCD"]["journey_ids"], [user.pk, additional_user.pk])
        self.assertEqual(by_stretch["ABCD"]["journey_ids"], [user.pk])
        self.assertEqual(
            [
                (entry["journey"].pk, entry["includes_stretch"])
                for entry in by_stretch["ABCD"]["fan_options"]
            ],
            [
                (first.pk, True), (duplicate_first.pk, False),
                (second.pk, False), (unrelated.pk, False),
            ],
        )
        self.assertTrue(
            all(
                leg.journey_id == user.pk
                for result in results
                for leg in result["legs"]
            )
        )
        self.assertEqual("".join(leg.train_number for leg in results[0]["legs"]), "BCD")

    def test_different_train_type_is_not_a_shared_stretch(self):
        user = self.journey("A", train_type="ICE")
        fan = self.journey("A", train_type="IC")
        self.user.journeys.add(user)
        self.fans.journeys.add(fan)
        self.assertEqual(find_encounter_stretches(user, fan), [])
        self.assertEqual(find_encounters_for_trip(self.user.pk), [])

    def test_repeated_legs_find_all_maximal_stretches(self):
        user = self.journey("AAA")
        fan = self.journey("AA")
        self.user.journeys.add(user)
        self.fans.journeys.add(fan)
        stretches = find_encounter_stretches(user, fan)
        self.assertEqual(
            [[(a.sequence, b.sequence) for a, b in stretch] for stretch in stretches],
            [[(0, 0), (1, 1)], [(0, 1)], [(1, 0), (2, 1)], [(2, 0)]],
        )
        results = find_encounters_for_trip(self.user.pk)
        self.assertEqual(
            {"".join(leg.train_number for leg in item["legs"]) for item in results},
            {"A", "AA"},
        )

    def test_repeated_legs_do_not_hide_a_longer_alignment(self):
        user = self.journey("AAB")
        fan = self.journey("AB")
        self.user.journeys.add(user)
        self.fans.journeys.add(fan)
        stretches = find_encounter_stretches(user, fan)
        self.assertEqual(
            [[(a.sequence, b.sequence) for a, b in stretch] for stretch in stretches],
            [[(0, 0)], [(1, 0), (2, 1)]],
        )
        self.assertEqual(
            {
                "".join(leg.train_number for leg in result["legs"])
                for result in find_encounters_for_trip(self.user.pk)
            },
            {"A", "AB"},
        )

    def test_coverage_share_is_ordered_before_departure(self):
        user = self.journey("AB")
        self.user.journeys.add(user)
        self.fans.journeys.add(self.journey("A"), self.journey("X"))
        other_match = Match.objects.create(
            external_id=2, home_team=self.fans.match.home_team,
            away_team=self.fans.match.away_team, kickoff=self.start,
        )
        other_fans = Trip.objects.create(
            trip_type=Trip.TripType.AWAY, origin="A", destination="G",
            travel_date=self.start.date(), match=other_match,
        )
        other_fans.journeys.add(self.journey("B"))
        results = find_encounters_for_trip(self.user.pk)
        self.assertEqual([item["other_trip"] for item in results], [other_fans, self.fans])
        self.assertEqual(
            [item["coverage"] for item in results],
            [{"included": 1, "total": 1}, {"included": 1, "total": 2}],
        )

    def test_shorter_full_coverage_and_same_stretch_for_two_fan_groups(self):
        user = self.journey("ABC")
        self.user.journeys.add(user)
        first = self.journey("AB")
        longer = self.journey("ABC")
        self.fans.journeys.add(first, longer)
        other_team = Team.objects.create(name="Other", hometown="Other")
        other_match = Match.objects.create(
            external_id=2, home_team=self.fans.match.home_team,
            away_team=other_team, kickoff=self.start,
        )
        other_fans = Trip.objects.create(
            trip_type=Trip.TripType.AWAY, origin="A", destination="G",
            travel_date=self.start.date(), match=other_match,
        )
        other_fans.journeys.add(self.journey("AB"))

        results = find_encounters_for_trip(self.user.pk)
        self.assertEqual(
            [(item["other_trip"].pk,
              "".join(leg.train_number for leg in item["legs"]),
              item["coverage"]) for item in results],
            [
                (self.fans.pk, "AB", {"included": 2, "total": 2}),
                (other_fans.pk, "AB", {"included": 1, "total": 1}),
                (self.fans.pk, "ABC", {"included": 1, "total": 2}),
            ],
        )

    def test_overlapping_fan_options_include_their_common_shared_stretch(self):
        user = self.journey("ABC")
        first = self.journey("AB")
        second = self.journey("BC")
        self.user.journeys.add(user)
        self.fans.journeys.add(first, second)

        results = find_encounters_for_trip(self.user.pk)

        common_stretch = next(
            result for result in results if len(result["legs"]) == 1
        )
        self.assertEqual(common_stretch["legs"][0].train_number, "B")
        self.assertEqual(common_stretch["coverage"], {"included": 2, "total": 2})
        self.assertEqual(common_stretch["journey_ids"], [user.pk])

    def test_same_journey_is_valid_and_filtering_and_order_are_stable(self):
        first = self.journey("AB")
        second = self.journey("CD")
        self.user.journeys.add(first, second)
        self.fans.journeys.add(first, second)
        other_user = Trip.objects.create(
            trip_type=Trip.TripType.USER, origin="A", destination="G",
            travel_date=self.start.date(),
        )
        other_user.journeys.add(first)
        farther_away = Trip.objects.create(
            trip_type=Trip.TripType.AWAY, origin="A", destination="G",
            travel_date=self.start.date() + timedelta(days=2), match=self.fans.match,
            direction=Trip.Direction.RETURN,
        )
        farther_away.journeys.add(first)
        results = find_encounters_for_trip(self.user.pk)
        self.assertEqual(
            ["".join(leg.train_number for leg in result["legs"]) for result in results],
            ["AB", "CD"],
        )
        self.assertTrue(all(result["other_trip"] == self.fans for result in results))
        self.assertEqual(
            [result["coverage"] for result in results],
            [{"included": 1, "total": 2}] * 2,
        )

    def test_missing_trip_raises(self):
        with self.assertRaises(Trip.DoesNotExist):
            find_encounters_for_trip(999999)

    def test_find_encounters_command_identifies_each_shared_stretch(self):
        journey = self.journey("A")
        self.user.journeys.add(journey)
        self.fans.journeys.add(journey)
        output = StringIO()

        call_command("find_encounters", trip_id=self.user.pk, stdout=output)

        self.assertEqual(Command.help, "Find Shared stretches for a specific Trip")
        self.assertIn(f"User journey IDs: {journey.pk}", output.getvalue())
        self.assertIn("Leg 1: RE A", output.getvalue())
        self.assertIn("10:00", output.getvalue())
        self.assertIn("10:20", output.getvalue())
