from django.core.management.base import BaseCommand, CommandError

from encounters.models import AwayTrip
from encounters.services.encounter_finder import find_encounters_for_away_trip


class Command(BaseCommand):
    help = "Find all encounters for a specific AwayTrip on its matchday"

    def add_arguments(self, parser):
        parser.add_argument(
            "--away_trip_id",
            type=int,
            required=True,
            help="ID of the AwayTrip to find encounters for",
        )

    def handle(self, *args, **options):
        away_trip_id = options["away_trip_id"]

        try:
            away_trip = AwayTrip.objects.select_related(
                "match__away_team", "match__home_team"
            ).get(id=away_trip_id)
        except AwayTrip.DoesNotExist:
            raise CommandError(f"AwayTrip with id {away_trip_id} does not exist")

        self.stdout.write(
            self.style.SUCCESS(
                f"Finding encounters for {away_trip.match.away_team.name} → "
                f"{away_trip.match.home_team.name} on {away_trip.match.kickoff.date()}"
            )
        )

        encounters = find_encounters_for_away_trip(away_trip_id)

        if not encounters:
            self.stdout.write(self.style.WARNING("No encounters found."))
            return

        self.stdout.write(self.style.SUCCESS(f"Found {len(encounters)} encounter(s):"))

        for encounter in encounters:
            trip_a = encounter.journey_a.away_trips.first()
            trip_b = encounter.journey_b.away_trips.first()
            team_a = trip_a.match.away_team.name if trip_a else "?"
            team_b = trip_b.match.away_team.name if trip_b else "?"

            num_legs = encounter.encounter_legs.count()
            first_leg = encounter.encounter_legs.first()
            last_leg = encounter.encounter_legs.last()

            if first_leg:
                self.stdout.write(
                    f"  • {team_a} ↔ {team_b}: "
                    f"{first_leg.leg_a.origin.name} → {last_leg.leg_a.destination.name} "
                    f"({num_legs} leg{'s' if num_legs > 1 else ''})"
                )
