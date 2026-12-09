import os
from datetime import timedelta
from unittest import skipUnless

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from transport.models import Journey, Leg, Station
from transport.services.railway import RailwayService


@skipUnless(os.environ.get("FANROUTE_LIVE_TESTS") == "1", "Live API test is opt-in")
class RailwayServiceIntegrationTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()
        self.departure = timezone.now() + timedelta(days=1)

    def test_real_api_station_lookup(self):
        for city in ("Berlin", "München", "Frankfurt", "Dortmund"):
            with self.subTest(city=city):
                stops = self.service._RailwayService__lookup_station_ids(city, limit=1)
                self.assertEqual(len(stops), 1)
                self.assertIsInstance(stops[0]["id"], str)
                self.assertTrue(stops[0]["name"])

    def test_real_api_journey_search(self):
        journeys = self.service.get_journeys(
            "Berlin", "München", departure_time=self.departure, results=2
        )
        self.assertIsInstance(journeys, list)
        self.assertTrue(journeys)
        self.assertTrue(journeys[0]["legs"])

    def test_real_api_response_structure_contract(self):
        journeys = self.service.get_journeys(
            "Frankfurt", "München", departure_time=self.departure, results=1
        )
        self.assertTrue(journeys)
        transit_legs = [leg for leg in journeys[0]["legs"] if leg["mode"] != "WALK"]
        self.assertTrue(transit_legs)
        for leg in transit_legs:
            for key in ("from", "to", "startTime", "endTime"):
                self.assertIn(key, leg)
            for place in (leg["from"], leg["to"]):
                self.assertTrue(place.get("parentId") or place.get("stopId"))
                self.assertTrue(place["name"])

    def test_full_flow_api_to_database(self):
        journeys = self.service.get_and_save_journeys(
            "Frankfurt", "München", departure_time=self.departure, results=1
        )
        self.assertTrue(journeys)
        self.assertGreater(Journey.objects.count(), 0)
        self.assertGreater(Station.objects.count(), 0)
        self.assertGreater(Leg.objects.count(), 0)
        self.assertTrue(journeys[0].legs.exists())

    def test_berlin_to_munich_search(self):
        response = APIClient().get(
            "/api/journeys/search/",
            {
                "origin": "Berlin",
                "destination": "München",
                "datetime": self.departure.isoformat(),
                "mode": "departure",
                "window_hours": 12,
                "refresh": "true",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["journeys"])
        self.assertTrue(response.data["journeys"][0]["legs"])
