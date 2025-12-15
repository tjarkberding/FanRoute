from django.test import TestCase

from transport.services.railway import RailwayService


class RailwayServiceTestCase(TestCase):
    
    def setUp(self):
        self.service = RailwayService()

    def test_get_journeys_basic(self):
        journeys = self.service.get_journeys("Berlin", "Munich", results=2)
        self.assertIsInstance(journeys, list)
        self.assertLessEqual(len(journeys), 2)