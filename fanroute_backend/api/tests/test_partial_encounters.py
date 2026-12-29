from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from football.models import Match, Team
from transport.models import Trip
from transport.services.railway import RailwayService
from transport.tests.fake_transitous import FakeTransitous, leg, place


class PartialEncounterTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.time = datetime(2026, 3, 15, 10, tzinfo=timezone.utc)
        home = Team.objects.create(name="Home", hometown="München")
        away = Team.objects.create(name="Away", hometown="Frankfurt am Main")
        match = Match.objects.create(
            external_id=1234, home_team=home, away_team=away,
            kickoff=self.time + timedelta(hours=8),
        )
        self.user = Trip.objects.create(
            trip_type=Trip.TripType.USER, origin="Frankfurt", destination="München",
            travel_date=self.time.date(),
        )
        self.fans = Trip.objects.create(
            trip_type=Trip.TripType.AWAY, match=match, origin="Frankfurt",
            destination="München", travel_date=self.time.date(),
        )
        self.places = [
            place("de:06412:10:1:1", "Frankfurt"),
            place("de:05915:100:1:1", "Hamm"),
            place("de:06611:100:1:1", "Kassel"),
            place("de:09162:100:1:1", "München"),
        ]
        self.arrivals = ["10:00", "10:58", "11:58", "13:00"]
        self.departures = ["10:00", "11:00", "12:00", "13:00"]

    def timestamp(self, time):
        return f"2026-03-15T{time}:00Z"

    def leg_data(self, first, last, train="ICE 1123"):
        data = leg(
            self.places[first], self.places[last],
            self.timestamp(self.departures[first]), self.timestamp(self.arrivals[last]),
            train=train,
        )
        data["intermediateStops"] = [
            {
                **self.places[index],
                "scheduledArrival": self.timestamp(self.arrivals[index]),
                "scheduledDeparture": self.timestamp(self.departures[index]),
            }
            for index in range(first + 1, last)
        ]
        return data

    def journey(self, *legs):
        api = FakeTransitous([{"legs": list(legs)}])
        with patch("transport.services.railway.requests.get", side_effect=api):
            return RailwayService().get_or_fetch_journeys(
                origin="Frankfurt am Main", destination="München",
                earliest_time=self.time, latest_time=self.time + timedelta(hours=5),
                mode="departure", force_refresh=True,
            )[0]

    def test_partial_stretches_and_coverage_through_encounter_api(self):
        user = self.journey(self.leg_data(0, 3))
        full = self.journey(self.leg_data(0, 3))
        later = self.journey(self.leg_data(1, 3))
        middle = self.journey(self.leg_data(1, 2))
        self.user.journeys.add(user)
        self.fans.journeys.add(full, later, middle)

        response = self.client.get(f"/api/trips/{self.user.id}/encounters/")

        self.assertEqual(response.status_code, 200)
        encounters = {
            (item["legs"][0]["origin"]["name"], item["legs"][-1]["destination"]["name"]): item
            for item in response.json()["encounters"]
        }
        self.assertEqual(set(encounters), {
            ("Frankfurt", "München"), ("Hamm", "München"), ("Hamm", "Kassel"),
        })
        self.assertEqual(encounters[("Frankfurt", "München")]["coverage"],
                         {"included": 1, "total": 3})
        self.assertEqual(encounters[("Hamm", "München")]["coverage"],
                         {"included": 2, "total": 3})
        partial = encounters[("Hamm", "Kassel")]
        self.assertEqual(partial["coverage"], {"included": 3, "total": 3})
        self.assertEqual(partial["legs"][0]["departure_time"], "2026-03-15T11:00:00Z")
        self.assertEqual(partial["legs"][0]["arrival_time"], "2026-03-15T11:58:00Z")
        self.assertEqual(
            [stop["station"]["ibnr"] for stop in partial["fan_options"][0]["legs"][0]["stops"]],
            ["de:05915:100", "de:06611:100"],
        )

    def test_earlier_alighting_and_boarding_later_on_both_sides(self):
        for user_range, fan_range, expected in (
            ((0, 3), (0, 2), ("Frankfurt", "Kassel")),
            ((1, 3), (0, 2), ("Hamm", "Kassel")),
        ):
            with self.subTest(user=user_range, fans=fan_range):
                self.user.journeys.set([self.journey(self.leg_data(*user_range))])
                self.fans.journeys.set([self.journey(self.leg_data(*fan_range))])
                response = self.client.get(f"/api/trips/{self.user.id}/encounters/")
                self.assertEqual(response.status_code, 200)
                encounters = response.json()["encounters"]
                self.assertEqual(len(encounters), 1)
                self.assertEqual(
                    (encounters[0]["legs"][0]["origin"]["name"],
                     encounters[0]["legs"][-1]["destination"]["name"]),
                    expected,
                )

    def test_touching_at_one_station_is_not_an_encounter(self):
        self.user.journeys.add(self.journey(self.leg_data(0, 1)))
        self.fans.journeys.add(self.journey(self.leg_data(1, 3)))
        response = self.client.get(f"/api/trips/{self.user.id}/encounters/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["encounters"], [])

    def test_different_trains_do_not_match_shared_stops(self):
        self.user.journeys.add(self.journey(self.leg_data(0, 3)))
        self.fans.journeys.add(self.journey(self.leg_data(1, 3, "ICE 456")))
        response = self.client.get(f"/api/trips/{self.user.id}/encounters/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["encounters"], [])

    def test_same_stretch_with_mixed_stop_data_has_one_encounter_and_coverage(self):
        user_leg = self.leg_data(0, 3)
        user_leg.pop("intermediateStops")
        self.user.journeys.add(self.journey(user_leg))

        loaded = self.leg_data(0, 3)
        legacy = self.leg_data(0, 3)
        legacy.pop("intermediateStops")
        first_transfer = leg(
            self.places[3], self.places[0], self.timestamp("13:15"),
            self.timestamp("14:15"), train="ICE 456",
        )
        second_transfer = leg(
            self.places[3], self.places[0], self.timestamp("13:15"),
            self.timestamp("14:15"), train="ICE 789",
        )
        self.fans.journeys.add(
            self.journey(loaded, first_transfer),
            self.journey(legacy, second_transfer),
        )

        response = self.client.get(f"/api/trips/{self.user.id}/encounters/")

        self.assertEqual(response.status_code, 200)
        encounters = response.json()["encounters"]
        self.assertEqual(len(encounters), 1)
        self.assertEqual(encounters[0]["coverage"], {"included": 2, "total": 2})
        self.assertEqual(
            (encounters[0]["legs"][0]["origin"]["name"],
             encounters[0]["legs"][-1]["destination"]["name"]),
            ("Frankfurt", "München"),
        )

    def test_shared_stretch_continues_across_train_change(self):
        user = self.journey(self.leg_data(0, 2), self.leg_data(2, 3, "ICE 456"))
        fans = self.journey(self.leg_data(1, 2), self.leg_data(2, 3, "ICE 456"))
        self.user.journeys.add(user)
        self.fans.journeys.add(fans)
        response = self.client.get(f"/api/trips/{self.user.id}/encounters/")
        self.assertEqual(response.status_code, 200)
        encounters = response.json()["encounters"]
        self.assertEqual(len(encounters), 1)
        self.assertEqual(
            [(item["origin"]["name"], item["destination"]["name"])
             for item in encounters[0]["legs"]],
            [("Hamm", "Kassel"), ("Kassel", "München")],
        )

    def test_legacy_legs_without_stops_still_match(self):
        first = self.leg_data(0, 3)
        del first["intermediateStops"]
        user = self.journey(first)
        self.user.journeys.add(user)
        self.fans.journeys.add(user)
        response = self.client.get(f"/api/trips/{self.user.id}/encounters/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["encounters"]), 1)

    def test_encounter_queries_do_not_grow_with_legs_or_stops(self):
        self.user.journeys.add(self.journey(self.leg_data(0, 3)))
        self.fans.journeys.add(self.journey(self.leg_data(1, 3)))
        url = f"/api/trips/{self.user.id}/encounters/"
        with CaptureQueriesContext(connection) as initial:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        self.fans.journeys.add(
            self.journey(self.leg_data(0, 2), self.leg_data(2, 3, "ICE 456")),
            self.journey(self.leg_data(0, 3, "ICE 789")),
        )
        with CaptureQueriesContext(connection) as expanded:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(expanded), len(initial))
