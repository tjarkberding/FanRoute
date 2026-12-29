from datetime import date, datetime
from zoneinfo import ZoneInfo
import requests

class FootballService:
    """
    Service to fetch football match data.
    """
    
    def __init__(self):
        self.BASE_URL = "https://api.openligadb.de/"

    def get_next_matchday(self, now: datetime, league: str) -> list[dict]:
        season_year = self._get_year_of_season_start(now.astimezone(
            ZoneInfo("Europe/Berlin")
        ).date())
        response = requests.get(
            f"{self.BASE_URL}/getmatchdata/{league}/{season_year}", params={}
        )
        response.raise_for_status()
        future = []
        for match in response.json():
            kickoff = datetime.fromisoformat(match["matchDateTime"])
            if kickoff.tzinfo is None:
                kickoff = kickoff.replace(tzinfo=ZoneInfo("Europe/Berlin"))
            if kickoff > now:
                future.append({
                    "id": match["matchID"],
                    "home_team": match["team1"]["teamName"],
                    "away_team": match["team2"]["teamName"],
                    "kickoff": kickoff,
                    "group": match["group"]["groupOrderID"],
                })
        if not future:
            return []
        group = min(future, key=lambda match: match["kickoff"])["group"]
        return [match for match in future if match["group"] == group]
        
        
    #Test dafür schreiben    
    def get_league_matches(self, match_date: date, league: str) -> list[dict]:
        """
        Fetches football matches for a given date, league, and location.

        Args:
            match_date (date): The date for which to fetch matches.
            league (str): The league identifier.
            location (str): The location identifier.
        Returns:
            matches list[dict]: A list of matches with data for each match.
        """
        season_year = self._get_year_of_season_start(match_date)
        
        response = requests.get(
            f"{self.BASE_URL}/getmatchdata/{league}/{season_year}",
            params={}
        )
        response.raise_for_status()
        
        matches = response.json()
        
        filtered_matches = []
        for match in matches:
            match_datetime_str = match.get("matchDateTime", "")
            if match_datetime_str.startswith(match_date.isoformat()):
                kickoff = datetime.fromisoformat(match_datetime_str)
                if kickoff.tzinfo is None:
                    kickoff = kickoff.replace(tzinfo=ZoneInfo("Europe/Berlin"))
                filtered_matches.append({
                    "id": match.get("matchID"),
                    "home_team": match.get("team1", {}).get("teamName"),
                    "away_team": match.get("team2", {}).get("teamName"),
                    "kickoff": kickoff
                })
        
        return filtered_matches
    
    def _get_year_of_season_start(self, match_date: date) -> int:
        if match_date.month < 7:
            return match_date.year - 1
        else:
            return match_date.year
        
        