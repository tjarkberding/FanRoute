from collections import Counter

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from encounters.services.route_matcher import reconcile_postponed_matches, update_fan_trip
from football.services.mapper import MatchMapper
from football.services.matches import FootballService
from transport.models import Trip
from transport.services.railway import BERLIN_TIME, MalformedTransitousResponse, UnknownPlacesError


class Command(BaseCommand):
    help = "Update Fan group Trips for the next Matchday"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Search again even if recent")

    def handle(self, *args, **options):
        now = timezone.now()
        service = FootballService()
        try:
            season = service.get_season_matches(now.astimezone(BERLIN_TIME).date(),
                                                settings.FAN_TRIPS_LEAGUE)
        except requests.RequestException as exc:
            raise CommandError(f"OpenLigaDB request failed: {exc}") from exc

        matches = service.get_next_matchday(now, settings.FAN_TRIPS_LEAGUE, season)
        reconcile_postponed_matches(season, {match["id"] for match in matches}, now)
        counts = Counter(updated=0, reused=0, skipped=0, failed=0)
        if not matches:
            self.stdout.write("No future matches remain in this season.")
        mapper = MatchMapper()
        for data in matches:
            match = mapper.save_match(data)
            if any(team.hometown in ("", "Unknown") for team in (match.home_team, match.away_team)):
                self.stderr.write(self.style.WARNING(f"Unknown hometown for match {match}."))
                counts["skipped"] += 2
                continue
            for direction in Trip.Direction:
                try:
                    result = update_fan_trip(
                        match, direction, timezone.now(), force=options["force"]
                    )
                except (requests.RequestException, UnknownPlacesError,
                        MalformedTransitousResponse) as exc:
                    self.stderr.write(
                        self.style.WARNING(f"Trip {match} ({direction}) failed: {exc}")
                    )
                    counts["failed"] += 1
                else:
                    counts[result.value] += 1
        self.stdout.write(", ".join(f"{name}: {counts[name]}" for name in counts))
