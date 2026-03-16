from unittest import skip

from django.test import TestCase

from transport.models import Journey, Leg, Station
from transport.services.railway import RailwayService


class RailwayServiceIntegrationTestCase(TestCase):
    """
    Integration tests that make real API calls to Deutsche Bahn (v6.db.transport.rest).

    These tests are slow and depend on external network availability.
    They serve as a contract check: if an API change breaks the response
    structure our code relies on, these tests will catch it.

    Run explicitly with:
        python manage.py test transport.tests.test_integration

    Remove the @skip decorator to actually execute them.
    """

    def setUp(self):
        self.service = RailwayService()

    @skip("Integration test - makes real API call to Deutsche Bahn")
    def test_real_api_station_lookup(self):
        """Verify the /locations endpoint still returns stop/station objects with id and name."""
        results = self.service._RailwayService__lookup_station_ids("Frankfurt", limit=3)

        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0)

        for station in results:
            self.assertIn("id", station)
            self.assertIn("name", station)
            self.assertIsInstance(station["id"], str)
            self.assertIsInstance(station["name"], str)

        print(f"\n[integration] station lookup: {results}")

    @skip("Integration test - makes real API call to Deutsche Bahn")
    def test_real_api_journey_search(self):
        """Verify the /journeys endpoint returns journeys with the expected structure."""
        journeys = self.service.get_journeys("Stuttgart", "München", results=2)

        self.assertIsInstance(journeys, list)
        self.assertLessEqual(len(journeys), 2)

        if journeys:
            journey = journeys[0]
            self.assertIn("legs", journey)
            self.assertIsInstance(journey["legs"], list)
            self.assertGreater(len(journey["legs"]), 0)

            leg = journey["legs"][0]
            self.assertIn("origin", leg)
            self.assertIn("destination", leg)
            self.assertIn("departure", leg)
            self.assertIn("arrival", leg)

        print(f"\n[integration] journey search returned {len(journeys)} journey(s)")

    @skip("Integration test - makes real API call to Deutsche Bahn")
    def test_real_api_response_structure_contract(self):
        """
        Assert that the API response structure our mapper depends on has not changed.
        If this test fails after a period of working, the API contract has changed.
        """
        journeys = self.service.get_journeys("Frankfurt", "München", results=1)

        self.assertIsInstance(journeys, list)
        if not journeys:
            self.skipTest("No journeys returned - cannot verify structure")

        leg = journeys[0]["legs"][0]

        # Fields the mapper reads
        self.assertIn("origin", leg)
        self.assertIn("destination", leg)
        self.assertIn("departure", leg)
        self.assertIn("arrival", leg)

        self.assertIn("id", leg["origin"])
        self.assertIn("name", leg["origin"])
        self.assertIn("id", leg["destination"])
        self.assertIn("name", leg["destination"])

    @skip("Integration test - full end-to-end with database write")
    def test_full_flow_api_to_database(self):
        """
        Call get_and_save_journeys and verify Journey/Station/Leg objects land in the DB.
        """
        journeys = self.service.get_and_save_journeys("Stuttgart", "München", results=1)

        self.assertIsInstance(journeys, list)
        self.assertGreater(Journey.objects.count(), 0)
        self.assertGreater(Station.objects.count(), 0)

        if journeys:
            journey = journeys[0]
            self.assertIsNotNone(journey.origin)
            self.assertIsNotNone(journey.destination)
            self.assertIsNotNone(journey.departure_time)
            self.assertIsNotNone(journey.arrival_time)
            self.assertGreater(journey.legs.count(), 0)

            leg = journey.legs.first()
            self.assertIsNotNone(leg.origin)
            self.assertIsNotNone(leg.destination)

        print(
            f"\n[integration] DB state — "
            f"Journeys: {Journey.objects.count()}, "
            f"Stations: {Station.objects.count()}, "
            f"Legs: {Leg.objects.count()}"
        )
