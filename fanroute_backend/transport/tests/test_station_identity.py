from django.test import TestCase

from transport.models import Station
from transport.services.mapper import JourneyMapper
from transport.tests.fake_transitous import itinerary, place


class StationIdentityTestCase(TestCase):
    def station_ids(self, *places):
        mapper = JourneyMapper()
        return [
            mapper.create_journeys([itinerary(origin=origin)])[0].origin.stop_id
            for origin in places
        ]

    def test_feed_and_platform_variants_of_one_station_are_one_station(self):
        ids = self.station_ids(
            place("de-DELFI_de:05913:131", "Dortmund Hbf"),
            place("at-Railway-Current-Reference-Data-2026_de:05913:131:92:18", "Dortmund Hbf"),
            place("at-Railway-Current-Reference-Data-2027_de:05913:131:92:18", "Dortmund Hbf"),
            place("de-DELFI_de:05913:131_G", "Dortmund Hbf"),
        )
        self.assertEqual(ids, ["de:05913:131"] * 4)
        self.assertEqual(Station.objects.filter(stop_id="de:05913:131").count(), 1)

    def test_ids_without_a_german_station_number_use_the_parent_stop(self):
        ids = self.station_ids(
            place("feed_platform-1", "Zürich HB", parent_id="feed_zurich"),
            place("de-VBN_490800655208", "Wolfsburg Hauptbahnhof"),
        )
        self.assertEqual(ids, ["feed_zurich", "de-VBN_490800655208"])
