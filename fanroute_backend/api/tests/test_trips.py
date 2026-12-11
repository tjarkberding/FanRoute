from datetime import datetime, timezone

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from transport.models import Trip, Station, Journey, Leg
from football.models import Team, Match


class TripViewSetTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.list_url = "/api/trips/"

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
        Trip.objects.create(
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

    def test_create_trip_sets_user_type(self):
        """POST /api/trips/ creates a USER trip"""
        data = {
            "origin": "Berlin",
            "destination": "Hamburg",
            "travel_date": "2025-04-01",
        }

        response = self.client.post(self.list_url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["trip_type"], "USER")
        self.assertEqual(response.data["origin"], "Berlin")
        self.assertEqual(response.data["destination"], "Hamburg")

        # Verify in database
        trip = Trip.objects.get(id=response.data["id"])
        self.assertEqual(trip.trip_type, Trip.TripType.USER)

    def test_create_trip_with_journey_ids(self):
        """Can associate journeys via journey_ids"""
        # Create journeys
        station_a = Station.objects.create(name="Berlin Hbf", stop_id="8000001")
        station_b = Station.objects.create(name="Hamburg Hbf", stop_id="8000002")
        journey1 = Journey.objects.create(
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 4, 1, 10, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 4, 1, 12, 0, tzinfo=timezone.utc),
        )
        journey2 = Journey.objects.create(
            origin=station_a,
            destination=station_b,
            departure_time=datetime(2025, 4, 1, 14, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2025, 4, 1, 16, 0, tzinfo=timezone.utc),
        )

        data = {
            "origin": "Berlin",
            "destination": "Hamburg",
            "travel_date": "2025-04-01",
            "journey_ids": [journey1.id, journey2.id],
        }

        response = self.client.post(self.list_url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data["journeys"]), 2)

        # Verify in database
        trip = Trip.objects.get(id=response.data["id"])
        self.assertEqual(trip.journeys.count(), 2)

    def test_create_trip_validation_error_missing_fields(self):
        """400 error for missing required fields"""
        data = {
            "origin": "Berlin",
            # Missing destination and travel_date
        }

        response = self.client.post(self.list_url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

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
