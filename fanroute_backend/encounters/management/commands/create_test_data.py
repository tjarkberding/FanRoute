from datetime import date, datetime, timezone

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from football.models import Team, Match
from transport.models import Station, Journey, Leg, Trip


# Transitous station keys (see transport.services.station_identity), so that the
# test data lines up with the stations a live journey search saves.
DORTMUND_HBF = "de:05913:131"
STUTTGART_HBF = "de:08111:6115"
FRANKFURT_HBF = "de:06412:10"
MUENCHEN_HBF = "de:09162:100"
TEST_STOP_IDS = [DORTMUND_HBF, STUTTGART_HBF, FRANKFURT_HBF, MUENCHEN_HBF]
TEST_TRAVEL_DATE = date(2025, 3, 15)


class Command(BaseCommand):
    help = "Create test data for demonstrating the encounter finder"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clean",
            action="store_true",
            help="Delete existing test data before creating new data",
        )

    def handle(self, *args, **options):
        if options["clean"]:
            self.clean_test_data()

        created = self.create_test_data()

        if created:
            self.stdout.write(self.style.SUCCESS("\nTest data created successfully!"))
            self.show_usage_instructions()
        else:
            self.stdout.write(self.style.WARNING("\nTest data already exists."))
            self.show_existing_data()
            self.stdout.write(self.style.WARNING("\nTo recreate test data, run:"))
            self.stdout.write("  python manage.py create_test_data --clean\n")

    def clean_test_data(self):
        """Delete existing test data"""
        self.stdout.write(self.style.WARNING("Cleaning existing test data..."))

        # Delete in reverse dependency order
        test_external_ids = [99901, 99902]
        test_team_names = ["Bayern Munich", "Dortmund", "Stuttgart"]

        # Get test matches
        test_matches = Match.objects.filter(external_id__in=test_external_ids)

        test_trips = Trip.objects.filter(match__in=test_matches)
        # Real searches save the same stations, so pick Journeys by Trip or test date.
        journey_ids = Journey.objects.filter(
            Q(trips__in=test_trips)
            | Q(
                origin__stop_id__in=TEST_STOP_IDS,
                destination__stop_id__in=TEST_STOP_IDS,
                departure_time__date=TEST_TRAVEL_DATE,
            )
        ).values_list("pk", flat=True)
        test_journeys = Journey.objects.filter(pk__in=list(journey_ids))

        # Delete legs, journeys, trips
        leg_count = Leg.objects.filter(journey__in=test_journeys).count()
        journey_count = test_journeys.count()
        trip_count = test_trips.count()

        Leg.objects.filter(journey__in=test_journeys).delete()
        test_journeys.delete()
        test_trips.delete()

        # Delete matches, teams, stations
        match_count = test_matches.count()
        test_matches.delete()

        team_count = Team.objects.filter(name__in=test_team_names).count()
        Team.objects.filter(name__in=test_team_names).delete()

        # Deleting a Station cascades to its Journeys, so keep the ones still in use.
        unused_stations = Station.objects.filter(
            stop_id__in=TEST_STOP_IDS,
            departures__isnull=True,
            arrivals__isnull=True,
            leg_departures__isnull=True,
            leg_arrivals__isnull=True,
        )
        station_count = unused_stations.count()
        unused_stations.delete()

        self.stdout.write(f"  Deleted {leg_count} Legs")
        self.stdout.write(f"  Deleted {journey_count} Journeys")
        self.stdout.write(f"  Deleted {trip_count} Trips")
        self.stdout.write(f"  Deleted {match_count} Matches")
        self.stdout.write(f"  Deleted {team_count} Teams")
        self.stdout.write(f"  Deleted {station_count} Stations")

    def create_test_data(self):
        """Create test data. Returns True if new data was created, False if already exists."""
        # Check if test data already exists
        if Match.objects.filter(external_id=99901).exists():
            return False

        self.stdout.write("Creating test data...\n")

        with transaction.atomic():
            # Create teams
            bayern, created = Team.objects.get_or_create(
                name="Bayern Munich", defaults={"hometown": "München"}
            )
            if created:
                self.stdout.write(f"  Created team: {bayern.name}")

            dortmund, created = Team.objects.get_or_create(
                name="Dortmund", defaults={"hometown": "Dortmund"}
            )
            if created:
                self.stdout.write(f"  Created team: {dortmund.name}")

            stuttgart, created = Team.objects.get_or_create(
                name="Stuttgart", defaults={"hometown": "Stuttgart"}
            )
            if created:
                self.stdout.write(f"  Created team: {stuttgart.name}")

            # Create stations
            dortmund_hbf, created = Station.objects.get_or_create(
                stop_id=DORTMUND_HBF, defaults={"name": "Dortmund Hbf"}
            )
            if created:
                self.stdout.write(f"  Created station: {dortmund_hbf.name}")

            stuttgart_hbf, created = Station.objects.get_or_create(
                stop_id=STUTTGART_HBF, defaults={"name": "Stuttgart Hbf"}
            )
            if created:
                self.stdout.write(f"  Created station: {stuttgart_hbf.name}")

            frankfurt_hbf, created = Station.objects.get_or_create(
                stop_id=FRANKFURT_HBF, defaults={"name": "Frankfurt Hbf"}
            )
            if created:
                self.stdout.write(f"  Created station: {frankfurt_hbf.name}")

            muenchen_hbf, created = Station.objects.get_or_create(
                stop_id=MUENCHEN_HBF, defaults={"name": "München Hbf"}
            )
            if created:
                self.stdout.write(f"  Created station: {muenchen_hbf.name}")

            # Create matches
            match_1, created = Match.objects.get_or_create(
                external_id=99901,
                defaults={
                    "home_team": bayern,
                    "away_team": dortmund,
                    "kickoff": datetime(2025, 3, 15, 15, 30, tzinfo=timezone.utc),
                },
            )
            if created:
                self.stdout.write(f"  Created match: {match_1} (ID: {match_1.id})")

            match_2, created = Match.objects.get_or_create(
                external_id=99902,
                defaults={
                    "home_team": bayern,
                    "away_team": stuttgart,
                    "kickoff": datetime(2025, 3, 15, 18, 30, tzinfo=timezone.utc),
                },
            )
            if created:
                self.stdout.write(f"  Created match: {match_2} (ID: {match_2.id})")

            # Create journeys
            journey_dortmund = Journey.objects.create(
                origin=dortmund_hbf,
                destination=muenchen_hbf,
                departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
            )

            journey_stuttgart = Journey.objects.create(
                origin=stuttgart_hbf,
                destination=muenchen_hbf,
                departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
            )

            # User trip: Frankfurt -> Munich, sharing the Frankfurt->Munich leg
            journey_frankfurt = Journey.objects.create(
                origin=frankfurt_hbf,
                destination=muenchen_hbf,
                departure_time=datetime(2025, 3, 15, 12, 15, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
            )

            # Create legs for Dortmund journey
            Leg.objects.create(
                journey=journey_dortmund,
                origin=dortmund_hbf,
                destination=frankfurt_hbf,
                departure_time=datetime(2025, 3, 15, 10, 0, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
                train_type="ICE",
                train_number="123",
                sequence=1,
            )

            Leg.objects.create(
                journey=journey_dortmund,
                origin=frankfurt_hbf,
                destination=muenchen_hbf,
                departure_time=datetime(2025, 3, 15, 12, 15, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
                train_type="ICE",
                train_number="456",
                sequence=2,
            )

            # Create legs for Stuttgart journey
            Leg.objects.create(
                journey=journey_stuttgart,
                origin=stuttgart_hbf,
                destination=frankfurt_hbf,
                departure_time=datetime(2025, 3, 15, 11, 0, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 12, 0, tzinfo=timezone.utc),
                train_type="ICE",
                train_number="789",
                sequence=1,
            )

            Leg.objects.create(
                journey=journey_stuttgart,
                origin=frankfurt_hbf,
                destination=muenchen_hbf,
                departure_time=datetime(2025, 3, 15, 12, 15, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
                train_type="ICE",
                train_number="456",
                sequence=2,
            )

            # Create leg for the user Frankfurt journey (shared ICE 456 leg)
            Leg.objects.create(
                journey=journey_frankfurt,
                origin=frankfurt_hbf,
                destination=muenchen_hbf,
                departure_time=datetime(2025, 3, 15, 12, 15, tzinfo=timezone.utc),
                arrival_time=datetime(2025, 3, 15, 14, 0, tzinfo=timezone.utc),
                train_type="ICE",
                train_number="456",
                sequence=1,
            )

            # Create Trips (AWAY type)
            trip_1, created = Trip.objects.get_or_create(
                trip_type=Trip.TripType.AWAY,
                match=match_1,
                direction=Trip.Direction.OUTBOUND,
                defaults={
                    "origin": "Dortmund",
                    "destination": "München",
                    "travel_date": match_1.kickoff.date(),
                },
            )
            trip_1.journeys.add(journey_dortmund)
            if created:
                self.stdout.write(
                    f"  Created Trip: Dortmund → München (ID: {trip_1.id})"
                )

            trip_2, created = Trip.objects.get_or_create(
                trip_type=Trip.TripType.AWAY,
                match=match_2,
                direction=Trip.Direction.OUTBOUND,
                defaults={
                    "origin": "Stuttgart",
                    "destination": "München",
                    "travel_date": match_2.kickoff.date(),
                },
            )
            trip_2.journeys.add(journey_stuttgart)
            if created:
                self.stdout.write(
                    f"  Created Trip: Stuttgart → München (ID: {trip_2.id})"
                )

            # Create a USER trip from Frankfurt to Munich
            user_trip_1, created = Trip.objects.get_or_create(
                trip_type=Trip.TripType.USER,
                origin="Frankfurt",
                destination="München",
                travel_date=match_1.kickoff.date(),
                defaults={},
            )
            user_trip_1.journeys.add(journey_frankfurt)
            if created:
                self.stdout.write(
                    f"  Created USER Trip: Frankfurt → München (ID: {user_trip_1.id})"
                )

        return True

    def show_usage_instructions(self):
        """Show instructions for using the test data"""
        trips = Trip.objects.filter(match__external_id__in=[99901, 99902]).order_by(
            "id"
        )

        self.stdout.write("\nTo find encounters, run:")
        for trip in trips:
            self.stdout.write(f"  python manage.py find_encounters --trip_id {trip.id}")

    def show_existing_data(self):
        """Show existing test data"""
        trips = Trip.objects.filter(match__external_id__in=[99901, 99902]).order_by(
            "id"
        )

        self.stdout.write("\nExisting test data:")
        for trip in trips:
            self.stdout.write(
                f"  Trip ID {trip.id}: {trip.origin} → {trip.destination}"
            )

        self.stdout.write("\nTo find encounters, run:")
        for trip in trips:
            self.stdout.write(f"  python manage.py find_encounters --trip_id {trip.id}")
