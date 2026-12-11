import os
from datetime import timedelta
from unittest import skipUnless
from unittest.mock import patch

import requests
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

    def test_real_api_cities_resolve_to_their_main_station(self):
        for city, station_id in (
            ("Berlin", "de:11000:900003200"),
            ("München", "de:09162:100"),
            ("Munich", "de:09162:100"),
            ("Frankfurt", "de:06412:10"),
            ("Frankfurt am Main", "de:06412:10"),
            ("Dortmund", "de:05913:131"),
            ("Cologne", "de:05315:11201"),
            ("Koeln", "de:05315:11201"),
            ("Muenchen", "de:09162:100"),
            ("Nuremberg", "de:09564:510"),
            ("Berlin Ostbahnhof", "de:11000:900120005"),
        ):
            with self.subTest(city=city):
                station = self.service.find_main_station(city)
                self.assertIsNotNone(station)
                self.assertEqual(station.key, station_id, station.name)

    def test_real_api_repeated_search_is_answered_from_the_cache(self):
        query = {
            "origin": "Frankfurt am Main",
            "destination": "München",
            "datetime": self.departure.isoformat(),
            "mode": "departure",
            "window_hours": 12,
        }
        client = APIClient()
        with patch("transport.services.railway.requests.get", wraps=requests.get) as spy:
            first = client.get("/api/journeys/search/", query)
            second = client.get("/api/journeys/search/", query)

        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.data["journeys"])
        self.assertEqual(second.data, first.data)
        plan_calls = [c for c in spy.call_args_list if c.args[0].endswith("/v6/plan")]
        self.assertEqual(len(plan_calls), 1)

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
