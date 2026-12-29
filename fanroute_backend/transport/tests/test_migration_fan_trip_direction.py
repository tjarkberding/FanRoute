from datetime import date, datetime, timezone

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class FanTripDirectionMigrationTests(TransactionTestCase):
    def test_existing_fan_trips_are_combined_without_losing_options(self):
        old = [("transport", "0006_alter_trip_destination_alter_trip_origin")]
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        executor = MigrationExecutor(connection)
        executor.migrate(old)
        apps = executor.loader.project_state(old).apps
        Team = apps.get_model("football", "Team")
        Match = apps.get_model("football", "Match")
        Station = apps.get_model("transport", "Station")
        Journey = apps.get_model("transport", "Journey")
        Trip = apps.get_model("transport", "Trip")
        home = Team.objects.create(name="Home", hometown="Home")
        away = Team.objects.create(name="Away", hometown="Away")
        now = datetime(2027, 1, 6, tzinfo=timezone.utc)
        match = Match.objects.create(external_id=1, home_team=home, away_team=away, kickoff=now)
        station = Station.objects.create(name="Station", stop_id="station")
        journeys = [
            Journey.objects.create(
                origin=station, destination=station, departure_time=now, arrival_time=now
            )
            for _ in range(2)
        ]
        trips = [
            Trip.objects.create(
                trip_type="AWAY", match=match, origin="Away", destination="Home",
                travel_date=date(2027, 1, 6),
            )
            for _ in range(2)
        ]
        for trip, journey in zip(trips, journeys, strict=True):
            trip.journeys.add(journey)
        user = Trip.objects.create(
            trip_type="USER", origin="Away", destination="Home", travel_date=date(2027, 1, 6)
        )

        executor = MigrationExecutor(connection)
        executor.migrate(latest)
        Trip = executor.loader.project_state(latest).apps.get_model("transport", "Trip")
        saved = Trip.objects.get(trip_type="AWAY", match_id=match.pk)
        self.assertEqual(saved.pk, trips[0].pk)
        self.assertEqual(saved.direction, "OUTBOUND")
        self.assertEqual(set(saved.journeys.values_list("pk", flat=True)), {j.pk for j in journeys})
        self.assertIsNone(Trip.objects.get(pk=user.pk).direction)
