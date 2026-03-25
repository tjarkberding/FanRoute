from django.core.management.base import BaseCommand, CommandError

from transport.models import Trip
from encounters.services.encounter_finder import find_encounters_for_trip


class Command(BaseCommand):
    help = "Find all encounters for a specific Trip on its travel date"

    def add_arguments(self, parser):
        parser.add_argument(
            "--trip_id",
            type=int,
            required=True,
            help="ID of the Trip to find encounters for",
        )

    def handle(self, *args, **options):
        trip_id = options["trip_id"]

        try:
            trip = Trip.objects.select_related(
                "match__away_team", "match__home_team"
            ).get(id=trip_id)
        except Trip.DoesNotExist:
            raise CommandError(f"Trip with id {trip_id} does not exist")

        if trip.trip_type == Trip.TripType.AWAY:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Finding encounters for {trip.match.away_team.name} → "
                    f"{trip.match.home_team.name} on {trip.travel_date}"
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Finding encounters for USER trip: {trip.origin} → "
                    f"{trip.destination} on {trip.travel_date}"
                )
            )

        encounters = find_encounters_for_trip(trip_id)

        if not encounters:
            self.stdout.write(self.style.WARNING("No encounters found."))
            return

        self.stdout.write(self.style.SUCCESS(f"Found {len(encounters)} encounter(s):"))

        for encounter in encounters:
            trip_a = encounter.journey_a.trips.first()
            trip_b = encounter.journey_b.trips.first()

            def trip_label(t):
                if not t:
                    return "?"
                if t.trip_type == "AWAY" and t.team:
                    return t.team.name
                return f"User ({t.origin})"

            label_a = trip_label(trip_a)
            label_b = trip_label(trip_b)

            num_legs = encounter.encounter_legs.count()
            first_leg = encounter.encounter_legs.first()
            last_leg = encounter.encounter_legs.last()

            if first_leg:
                self.stdout.write(
                    f"  • {label_a} ↔ {label_b}: "
                    f"{first_leg.leg_a.origin.name} → {last_leg.leg_a.destination.name} "
                    f"({num_legs} leg{'s' if num_legs > 1 else ''})"
                )
