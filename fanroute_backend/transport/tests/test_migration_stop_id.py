from datetime import date, datetime, timezone

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from rest_framework.test import APIClient


class StationStopIdMigrationTestCase(TransactionTestCase):
    migrate_from = [("transport", "0003_auto_20260325_1127")]
    migrate_to = [("transport", "0004_station_stop_id")]

    def test_cache_is_deleted_but_user_trip_survives(self):
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        Station = old_apps.get_model("transport", "Station")
        Journey = old_apps.get_model("transport", "Journey")
        Leg = old_apps.get_model("transport", "Leg")
        Trip = old_apps.get_model("transport", "Trip")

        origin = Station.objects.create(name="Berlin Hbf", ibnr="old-berlin")
        destination = Station.objects.create(name="München Hbf", ibnr="old-munich")
        now = datetime(2026, 3, 15, tzinfo=timezone.utc)
        journey = Journey.objects.create(
            origin=origin, destination=destination, departure_time=now, arrival_time=now
        )
        Leg.objects.create(
            journey=journey, origin=origin, destination=destination,
            departure_time=now, arrival_time=now,
        )
        trip = Trip.objects.create(
            trip_type="USER", origin="Berlin", destination="München", travel_date=date(2026, 3, 15)
        )
        trip.journeys.add(journey)

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        for model in ("Station", "Journey", "Leg"):
            self.assertEqual(new_apps.get_model("transport", model).objects.count(), 0)
        self.assertTrue(new_apps.get_model("transport", "Trip").objects.filter(pk=trip.pk).exists())
        MigrationExecutor(connection).migrate(latest)
        response = APIClient().get(f"/api/trips/{trip.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["journeys"], [])
