import os
from datetime import timedelta
from unittest import skipUnless

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient


@skipUnless(os.environ.get("FANROUTE_LIVE_TESTS") == "1", "Live API test is opt-in")
class RailwayServiceIntegrationTestCase(TestCase):
    def test_berlin_to_munich_search(self):
        response = APIClient().get(
            "/api/journeys/search/",
            {
                "origin": "Berlin Hbf",
                "destination": "München Hbf",
                "datetime": (timezone.now() + timedelta(days=1)).isoformat(),
                "mode": "departure",
                "window_hours": 12,
                "refresh": "true",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["journeys"])
        self.assertTrue(response.data["journeys"][0]["legs"])
