from datetime import date, datetime
from zoneinfo import ZoneInfo

import requests

BERLIN_TIME = ZoneInfo("Europe/Berlin")
REQUEST_TIMEOUT = 10


class FootballService:
    """Service to fetch football match data."""

    def __init__(self):
        self.BASE_URL = "https://api.openligadb.de/"

    def get_season_matches(self, match_date: date, league: str) -> list[dict]:
        season_year = self._get_year_of_season_start(match_date)
        response = requests.get(
            f"{self.BASE_URL}/getmatchdata/{league}/{season_year}",
            params={},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        matches = []
        for match in response.json():
            if not match.get("matchDateTime"):
                continue
            kickoff = datetime.fromisoformat(match["matchDateTime"])
            if kickoff.tzinfo is None:
                kickoff = kickoff.replace(tzinfo=BERLIN_TIME)
            matches.append({
                "id": match.get("matchID"),
                "home_team": match.get("team1", {}).get("teamName"),
                "away_team": match.get("team2", {}).get("teamName"),
                "kickoff": kickoff,
                "group": (match.get("group") or {}).get("groupOrderID"),
            })
        return matches

    def get_next_matchday(
        self, now: datetime, league: str, season_matches: list[dict] | None = None
    ) -> list[dict]:
        if season_matches is None:
            season_matches = self.get_season_matches(now.astimezone(BERLIN_TIME).date(), league)
        future = [
            match for match in season_matches
            if match["kickoff"] > now and match["group"] is not None
        ]
        if not future:
            return []
        group = min(future, key=lambda match: match["kickoff"])["group"]
        return [match for match in future if match["group"] == group]

    def get_league_matches(self, match_date: date, league: str) -> list[dict]:
        return [
            {key: value for key, value in match.items() if key != "group"}
            for match in self.get_season_matches(match_date, league)
            if match["kickoff"].astimezone(BERLIN_TIME).date() == match_date
        ]

    def _get_year_of_season_start(self, match_date: date) -> int:
        return match_date.year - 1 if match_date.month < 7 else match_date.year
