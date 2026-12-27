from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from transport.models import Trip, Station, Journey, Leg
from transport.tests.fake_transitous import FakeTransitous, itinerary, place
from football.models import Team, Match


class TripViewSetTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.list_url = "/api/trips/"

    def search_journey(
        self,
        start="2026-03-28T23:30:00Z",
        end="2026-03-29T02:00:00Z",
        origin=None,
        destination=None,
    ):
        api = FakeTransitous([itinerary(start, end, origin, destination)])
        with patch("transport.services.railway.requests.get", side_effect=api):
            response = self.client.get(
                "/api/journeys/search/",
                {
                    "origin": "Frankfurt am Main",
                    "destination": "München",
                    "datetime": start,
                    "mode": "departure",
                },
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["journeys"][0]

    def test_list_trips_returns_user_trips_only(self):
        """GET /api/trips/ only returns USER trips"""
        # Create a USER trip
        user_trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        # Create an AWAY trip (should not appear in the list)
        home_team = Team.objects.create(name="Bayern Munich", hometown="München")
        away_team = Team.objects.create(name="Dortmund", hometown="Dortmund")
        kickoff = datetime(2025, 3, 15, 15, 30, tzinfo=timezone.utc)
        match = Match.objects.create(
            external_id=12345,
            home_team=home_team,
            away_team=away_team,
            kickoff=kickoff,
        )
        away_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=match,
            origin="Dortmund",
            destination="München",
            travel_date=kickoff.date(),
        )

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], user_trip.id)
        self.assertEqual(response.data[0]["trip_type"], "USER")
        self.assertEqual(
            self.client.get(f"{self.list_url}{away_trip.id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_create_trip_from_journey_uses_station_names_and_german_departure_date(self):
        journey = self.search_journey()

        response = self.client.post(
            self.list_url, {"journey_id": journey["id"]}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["trip_type"], "USER")
        self.assertEqual(response.data["origin"], "Frankfurt (Main) Hauptbahnhof")
        self.assertEqual(response.data["destination"], "München Hbf")
        self.assertEqual(response.data["travel_date"], "2026-03-29")
        self.assertEqual([option["id"] for option in response.data["journeys"]], [journey["id"]])

        trip = Trip.objects.get(id=response.data["id"])
        self.assertEqual(trip.journeys.count(), 1)

    def test_create_trip_with_200_character_station_names(self):
        origin = "A" * 200
        destination = "B" * 200
        journey = self.search_journey(
            origin=place("de:11000:900003201", origin),
            destination=place("de:02000:8096001", destination),
        )

        response = self.client.post(
            self.list_url, {"journey_id": journey["id"]}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["origin"], origin)
        self.assertEqual(response.data["destination"], destination)
        trip = self.client.get(f"{self.list_url}{response.data['id']}/")
        self.assertEqual(trip.status_code, status.HTTP_200_OK)
        self.assertEqual(trip.data["origin"], origin)
        self.assertEqual(trip.data["destination"], destination)

    def test_create_trip_requires_a_known_journey_id(self):
        for data in ({}, {"journey_id": 99999}):
            with self.subTest(data=data):
                response = self.client.post(self.list_url, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_trip_rejects_extra_fields(self):
        journey = self.search_journey()
        trip_response = self.client.post(
            self.list_url, {"journey_id": journey["id"]}, format="json"
        )
        trip_id = trip_response.data["id"]

        for method in ("put", "patch"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    f"{self.list_url}{trip_id}/",
                    {
                        "journey_id": journey["id"],
                        "origin": "Spoofed origin",
                        "destination": "Spoofed destination",
                        "travel_date": "2030-01-01",
                        "journey_ids": [journey["id"]],
                    },
                    format="json",
                )

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                trip = self.client.get(f"{self.list_url}{trip_id}/").data
                self.assertEqual(trip["origin"], "Frankfurt (Main) Hauptbahnhof")
                self.assertEqual(trip["destination"], "München Hbf")
                self.assertEqual(trip["travel_date"], "2026-03-29")
                self.assertEqual([option["id"] for option in trip["journeys"]], [journey["id"]])

    def test_update_trip_derives_fields_from_new_journey(self):
        journey = self.search_journey()
        second_journey = self.search_journey(
            start="2026-03-29T23:30:00Z",
            end="2026-03-30T02:00:00Z",
            origin=place("de:11000:900003201", "Berlin Hbf"),
            destination=place("de:02000:8096001", "Hamburg Hbf"),
        )
        for method in ("put", "patch"):
            with self.subTest(method=method):
                created = self.client.post(
                    self.list_url, {"journey_id": journey["id"]}, format="json"
                )
                url = f"{self.list_url}{created.data['id']}/"
                response = getattr(self.client, method)(
                    url, {"journey_id": second_journey["id"]}, format="json"
                )

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["origin"], "Berlin Hbf")
                self.assertEqual(response.data["destination"], "Hamburg Hbf")
                self.assertEqual(response.data["travel_date"], "2026-03-30")
                self.assertEqual(
                    [option["id"] for option in response.data["journeys"]],
                    [second_journey["id"]],
                )
                self.assertEqual(self.client.get(url).data, response.data)

    def test_existing_trip_with_multiple_journeys_still_loads(self):
        origin = Station.objects.create(name="Berlin Hbf", stop_id="8000001")
        destination = Station.objects.create(name="Hamburg Hbf", stop_id="8000002")
        journeys = [
            Journey.objects.create(
                origin=origin,
                destination=destination,
                departure_time=datetime(2025, 4, 1, hour, 0, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 4, 1, hour + 2, 0, tzinfo=timezone.utc),
            )
            for hour in (10, 14)
        ]
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="Hamburg",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )
        trip.journeys.add(*journeys)

        response = self.client.get(f"{self.list_url}{trip.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {option["id"] for option in response.data["journeys"]},
            {journey.id for journey in journeys},
        )

    def test_create_trip_rejects_the_old_input_fields(self):
        journey = self.search_journey()
        old_fields = {
            "origin": "Berlin",
            "destination": "Hamburg",
            "travel_date": "2025-04-01",
            "journey_ids": [journey["id"]],
        }
        for field, value in old_fields.items():
            with self.subTest(field=field):
                response = self.client.post(
                    self.list_url,
                    {"journey_id": journey["id"], field: value},
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.assertEqual(self.client.get(self.list_url).data, [])

    def test_retrieve_trip(self):
        """GET /api/trips/{id}/ returns trip details"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        response = self.client.get(f"{self.list_url}{trip.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], trip.id)
        self.assertEqual(response.data["origin"], "Berlin")

    def test_retrieve_trip_not_found(self):
        """404 for non-existent trip"""
        response = self.client.get(f"{self.list_url}99999/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_trip(self):
        """DELETE /api/trips/{id}/ removes trip"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        response = self.client.delete(f"{self.list_url}{trip.id}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Trip.objects.filter(id=trip.id).exists())

    def test_encounters_endpoint_returns_encounters(self):
        """GET /api/trips/{id}/encounters/ returns encounter list"""
        # Create a USER trip
        station_a = Station.objects.create(name="Station A", stop_id="8000001")
        station_b = Station.objects.create(name="Station B", stop_id="8000002")

        journey_1 = Journey.objects.create(
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
        )

        journey_2 = Journey.objects.create(
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 13, 0, tzinfo=timezone.utc),
        )

        user_trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=datetime(2025, 3, 15, tzinfo=timezone.utc).date(),
        )
        user_trip.journeys.add(journey_1)

        # Create an AWAY trip
        home_team = Team.objects.create(name="Bayern Munich", hometown="München")
        away_team = Team.objects.create(name="Dortmund", hometown="Dortmund")
        kickoff = datetime(2025, 3, 15, 15, 30, tzinfo=timezone.utc)
        match = Match.objects.create(
            external_id=12345,
            home_team=home_team,
            away_team=away_team,
            kickoff=kickoff,
        )
        away_trip = Trip.objects.create(
            trip_type=Trip.TripType.AWAY,
            match=match,
            origin="Dortmund",
            destination="München",
            travel_date=kickoff.date(),
        )
        away_trip.journeys.add(journey_2)

        # Create matching legs
        Leg.objects.create(
            journey=journey_1,
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        Leg.objects.create(
            journey=journey_2,
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
            train_number="123",
            sequence=1,
        )

        response = self.client.get(f"{self.list_url}{user_trip.id}/encounters/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("encounters", response.data)
        self.assertEqual(len(response.data["encounters"]), 1)
        self.assertIn("other_trip", response.data["encounters"][0])
        self.assertEqual(
            response.data["encounters"][0]["other_trip"]["team_name"], "Dortmund"
        )

    def test_encounters_endpoint_empty_when_no_matches(self):
        """Returns empty list when no encounters"""
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin="Berlin",
            destination="München",
            travel_date=datetime(2025, 4, 1, tzinfo=timezone.utc).date(),
        )

        response = self.client.get(f"{self.list_url}{trip.id}/encounters/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("encounters", response.data)
        self.assertEqual(len(response.data["encounters"]), 0)
