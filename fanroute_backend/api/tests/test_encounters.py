from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from football.models import Match, Team
from transport.models import Journey, Leg, Station, Trip


class EncounterEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.departure = datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc)
        self.origin = Station.objects.create(name="Berlin Hbf", stop_id="8000001")
        self.destination = Station.objects.create(name="Hamburg Hbf", stop_id="8000002")
        self.user_trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="Hamburg",
            travel_date=self.departure.date(),
        )
        home = Team.objects.create(name="Hamburg", hometown="Hamburg")
        away = Team.objects.create(name="Berlin", hometown="Berlin")
        match = Match.objects.create(
            external_id=12345,
            home_team=home,
            away_team=away,
            kickoff=self.departure + timedelta(hours=5),
        )
        self.away_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=match,
            origin="Berlin",
            destination="Hamburg",
            travel_date=self.departure.date(),
        )

    def make_journey(self, number, departure=None):
        departure = departure or self.departure
        journey = Journey.objects.create(
            origin=self.origin,
            destination=self.destination,
            departure_time=departure,
            arrival_time=departure + timedelta(hours=2),
        )
        leg = Leg.objects.create(
            journey=journey,
            origin=self.origin,
            destination=self.destination,
            departure_time=departure,
            arrival_time=departure + timedelta(hours=2),
            train_type="ICE",
            train_number=number,
            sequence=1,
        )
        return journey, leg

    def make_away_trip(self, external_id, travel_date, leg_departure):
        kickoff = datetime.combine(travel_date, datetime.min.time(), tzinfo=timezone.utc)
        match = Match.objects.create(
            external_id=external_id,
            home_team=self.away_trip.match.home_team,
            away_team=self.away_trip.match.away_team,
            kickoff=kickoff,
        )
        trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=match,
            origin="Berlin",
            destination="Hamburg",
            travel_date=travel_date,
        )
        journey, _ = self.make_journey("123", leg_departure)
        trip.journeys.add(journey)
        return trip

    @patch("api.views.trips.find_encounters_for_trip")
    def test_serializes_grouped_encounter_and_all_fan_options(self, finder):
        user_journey, user_leg = self.make_journey("123")
        included_journey, included_leg = self.make_journey("123")
        excluded_journey, excluded_leg = self.make_journey("456")
        self.user_trip.journeys.add(user_journey)
        self.away_trip.journeys.add(included_journey, excluded_journey)
        finder.return_value = [{
            "other_trip": self.away_trip,
            "legs": [user_leg],
            "journey_ids": [user_journey.id],
            "fan_options": [
                {"journey": included_journey, "includes_stretch": True},
                {"journey": excluded_journey, "includes_stretch": False},
            ],
            "coverage": {"included": 1, "total": 2},
        }]

        response = self.client.get(f"/api/trips/{self.user_trip.id}/encounters/")

        self.assertEqual(response.status_code, 200)
        finder.assert_called_once_with(self.user_trip.id)
        result = response.json()["encounters"][0]
        self.assertEqual(set(result), {
            "other_trip", "legs", "journey_ids", "fan_options", "coverage",
        })
        self.assertEqual(result["other_trip"], {
            "id": self.away_trip.id,
            "trip_type": "AWAY",
            "direction": "OUTBOUND",
            "team_name": "Berlin",
            "origin": "Berlin",
            "destination": "Hamburg",
        })
        self.assertEqual(result["journey_ids"], [user_journey.id])
        self.assertEqual(result["coverage"], {"included": 1, "total": 2})
        self.assertEqual([leg["id"] for leg in result["legs"]], [user_leg.id])
        self.assertEqual(result["legs"][0]["origin"]["name"], "Berlin Hbf")
        options = result["fan_options"]
        self.assertEqual(len(options), 2)
        self.assertEqual(set(options[0]), {"id", "departure_time", "legs", "includes_stretch"})
        self.assertEqual([option["id"] for option in options], [
            included_journey.id, excluded_journey.id,
        ])
        self.assertEqual([option["includes_stretch"] for option in options], [True, False])
        self.assertEqual(options[0]["legs"][0]["id"], included_leg.id)
        self.assertEqual(options[1]["legs"][0]["id"], excluded_leg.id)
        self.assertEqual(options[0]["departure_time"], result["legs"][0]["departure_time"])

    def test_return_and_outbound_fan_trips_on_same_train_are_distinct(self):
        self.origin, self.destination = self.destination, self.origin
        user_journey, _ = self.make_journey("123")
        outbound_journey, _ = self.make_journey("123")
        return_journey, _ = self.make_journey("123")
        self.user_trip.origin, self.user_trip.destination = "Hamburg", "Berlin"
        self.user_trip.save()
        self.user_trip.journeys.add(user_journey)
        self.away_trip.journeys.add(outbound_journey)
        return_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            direction=Trip.Direction.RETURN,
            match=self.away_trip.match,
            origin="Hamburg",
            destination="Berlin",
            travel_date=self.departure.date(),
        )
        return_trip.journeys.add(return_journey)

        response = self.client.get(f"/api/trips/{self.user_trip.id}/encounters/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {(item["other_trip"]["id"], item["other_trip"]["direction"])
             for item in response.json()["encounters"]},
            {(self.away_trip.id, "OUTBOUND"), (return_trip.id, "RETURN")},
        )

    @patch("api.views.trips.find_encounters_for_trip", return_value=[])
    def test_returns_empty_list(self, finder):
        response = self.client.get(f"/api/trips/{self.user_trip.id}/encounters/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"encounters": []})
        finder.assert_called_once_with(self.user_trip.id)

    def test_real_finder_groups_options_and_is_repeatable(self):
        user_journey, user_leg = self.make_journey("123")
        duplicate_user_journey, _ = self.make_journey("123")
        other_user_journey, other_user_leg = self.make_journey("123")
        other_user_leg.sequence = 2
        other_user_leg.save(update_fields=["sequence"])
        prior_station = Station.objects.create(name="Potsdam", stop_id="8000003")
        other_user_journey.origin = prior_station
        other_user_journey.departure_time = self.departure - timedelta(hours=1)
        other_user_journey.save(update_fields=["origin", "departure_time"])
        Leg.objects.create(
            journey=other_user_journey,
            origin=prior_station,
            destination=self.origin,
            departure_time=self.departure - timedelta(hours=1),
            arrival_time=self.departure,
            train_number="42",
            sequence=1,
        )
        included_journey, _ = self.make_journey("123")
        duplicate_journey, _ = self.make_journey("123")
        excluded_journey, _ = self.make_journey("456")
        self.user_trip.journeys.add(user_journey, duplicate_user_journey, other_user_journey)
        self.away_trip.journeys.add(included_journey, duplicate_journey, excluded_journey)

        url = f"/api/trips/{self.user_trip.id}/encounters/"
        first = self.client.get(url)
        second = self.client.get(url)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json(), second.json())
        encounters = first.json()["encounters"]
        self.assertEqual(len(encounters), 1)
        encounter = encounters[0]
        self.assertEqual(encounter["other_trip"]["id"], self.away_trip.id)
        self.assertEqual([leg["id"] for leg in encounter["legs"]], [user_leg.id])
        self.assertEqual(encounter["journey_ids"], [user_journey.id, other_user_journey.id])
        self.assertEqual(encounter["coverage"], {"included": 1, "total": 2})
        self.assertEqual(
            [(option["id"], option["includes_stretch"]) for option in encounter["fan_options"]],
            [(included_journey.id, True), (excluded_journey.id, False)],
        )

    def test_encounters_include_trips_within_one_day_and_ignore_farther_dates(self):
        departure = datetime(2025, 3, 15, 23, 0, tzinfo=timezone.utc)
        user_journey, _ = self.make_journey("123", departure)
        same_day_journey, _ = self.make_journey("123", departure)
        self.user_trip.journeys.add(user_journey)
        self.away_trip.journeys.add(same_day_journey)

        previous_day = self.make_away_trip(
            12346, self.user_trip.travel_date - timedelta(days=1), departure
        )
        next_day = self.make_away_trip(
            12347, self.user_trip.travel_date + timedelta(days=1), departure
        )
        self.make_away_trip(
            12348, self.user_trip.travel_date - timedelta(days=2), departure
        )
        self.make_away_trip(
            12349, self.user_trip.travel_date + timedelta(days=2), departure
        )

        response = self.client.get(f"/api/trips/{self.user_trip.id}/encounters/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [
                encounter["other_trip"]["id"]
                for encounter in response.data["encounters"]
            ],
            [self.away_trip.id, previous_day.id, next_day.id],
        )

    def test_encounters_require_exact_leg_times_on_neighboring_dates(self):
        departure = datetime(2025, 3, 15, 23, 0, tzinfo=timezone.utc)
        user_journey, _ = self.make_journey("123", departure)
        self.user_trip.journeys.add(user_journey)
        self.make_away_trip(
            12346,
            self.user_trip.travel_date + timedelta(days=1),
            departure + timedelta(minutes=1),
        )

        response = self.client.get(f"/api/trips/{self.user_trip.id}/encounters/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["encounters"], [])

    @patch("api.views.trips.find_encounters_for_trip")
    def test_away_or_missing_trip_is_not_exposed(self, finder):
        for trip_id in (self.away_trip.id, 999999):
            with self.subTest(trip_id=trip_id):
                response = self.client.get(f"/api/trips/{trip_id}/encounters/")
                self.assertEqual(response.status_code, 404)
        finder.assert_not_called()
