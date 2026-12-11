from datetime import datetime, timezone
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from football.models import Match
from transport.models import Journey, Station


class CreateTestDataCommandTestCase(TestCase):
    def test_clean_recreates_seed_data_using_stop_ids(self):
        call_command("create_test_data", stdout=StringIO())
        original_station_ids = set(Station.objects.values_list("pk", flat=True))
        output = StringIO()
        call_command("create_test_data", clean=True, stdout=output)
        self.assertIn("Deleted 4 Stations", output.getvalue())
        self.assertEqual(Station.objects.count(), 4)
        self.assertFalse(Station.objects.filter(pk__in=original_station_ids).exists())
        self.assertEqual(Match.objects.filter(external_id__in=[99901, 99902]).count(), 2)

    def test_clean_keeps_searched_journeys_at_the_same_stations(self):
        call_command("create_test_data", stdout=StringIO())
        searched = Journey.objects.create(
            origin=Station.objects.get(stop_id="de:06412:10"),
            destination=Station.objects.get(stop_id="de:09162:100"),
            departure_time=datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc),
        )
        journey_count = Journey.objects.count()

        call_command("create_test_data", clean=True, stdout=StringIO())

        self.assertTrue(Journey.objects.filter(pk=searched.pk).exists())
        self.assertEqual(Journey.objects.count(), journey_count)
