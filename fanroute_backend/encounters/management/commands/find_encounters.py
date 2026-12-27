from django.core.management.base import BaseCommand, CommandError

from transport.models import Trip
from encounters.services.encounter_finder import find_encounters_for_trip


class Command(BaseCommand):
    help = "Find Shared stretches for a specific Trip"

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
        except Trip.DoesNotExist as exc:
            raise CommandError(f"Trip with id {trip_id} does not exist") from exc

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

        coverage_results = find_encounters_for_trip(trip_id)

        if not coverage_results:
            self.stdout.write(self.style.WARNING("No encounters found."))
            return

        self.stdout.write(
            self.style.SUCCESS(f"Found {len(coverage_results)} encounter(s):")
        )

        def trip_label(selected_trip):
            if selected_trip.trip_type == Trip.TripType.AWAY and selected_trip.team:
                return selected_trip.team.name
            return f"User ({selected_trip.origin})"

        for result in coverage_results:
            other_trip = result["other_trip"]
            legs = result["legs"]
            if not legs:
                continue

            first_leg = legs[0]
            last_leg = legs[-1]
            coverage = result.get("coverage")
            if isinstance(coverage, dict):
                coverage_label = f" (coverage {coverage['included']}/{coverage['total']})"
            else:
                coverage_label = ""
            self.stdout.write(
                f"  • {trip_label(trip)} ↔ {trip_label(other_trip)}: "
                f"{first_leg.origin.name} → {last_leg.destination.name} "
                f"({len(legs)} leg{'s' if len(legs) > 1 else ''})"
                f"{coverage_label}"
            )
            journey_ids = ", ".join(map(str, result["journey_ids"]))
            self.stdout.write(f"    User journey IDs: {journey_ids}")
            for index, leg in enumerate(legs, start=1):
                train = f"{leg.train_type} {leg.train_number}".strip()
                self.stdout.write(
                    f"    Leg {index}: {train} | {leg.origin.name} "
                    f"{leg.departure_time:%H:%M} → {leg.destination.name} "
                    f"{leg.arrival_time:%H:%M}"
                )
