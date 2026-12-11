from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from football.models import Match
from transport.models import Station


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
