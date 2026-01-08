from django.test import TestCase

from transport.services.railway import RailwayService


class RailwayServiceTestCase(TestCase):
    
    def setUp(self):
        self.service = RailwayService()

    def test_get_journeys_basic(self):
        journeys = self.service.get_journeys("Stuttgart", "Munich", results=2) #TODO: auf deutsche Namen testen
        print(journeys)
        self.assertIsInstance(journeys, list)
        self.assertLessEqual(len(journeys), 2)