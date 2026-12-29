from football.models import Match, Team


class MatchMapper:
    def save_match(self, api_data: dict) -> Match:
        home_team = self._save_team(api_data["home_team"])
        away_team = self._save_team(api_data["away_team"])

        match, created = Match.objects.get_or_create(
            external_id=api_data["id"],
            defaults={
                "home_team": home_team,
                "away_team": away_team,
                "kickoff": api_data["kickoff"],
            },
        )
        if not created:
            match.kickoff = api_data["kickoff"]
            match.home_team = home_team
            match.away_team = away_team
            match.save(update_fields=["kickoff", "home_team", "away_team"])
        return match

    def _save_team(self, team_name: str) -> Team:
        team_to_city = {
            "Borussia Dortmund": "Dortmund",
            "Borussia Mönchengladbach": "Mönchengladbach",
            "SC Freiburg": "Freiburg",
            "Hamburger SV": "Hamburg",
            "SV Werder Bremen": "Bremen",
            "TSG Hoffenheim": "Sinsheim",
            "1. FC Union Berlin": "Berlin",
            "1. FSV Mainz 05": "Mainz",
            "FC St. Pauli": "Hamburg",
            "RB Leipzig": "Leipzig",
            "1. FC Heidenheim 1846": "Heidenheim an der Brenz",
            "1. FC Köln": "Köln",
            "Bayer 04 Leverkusen": "Leverkusen",
            "VfB Stuttgart": "Stuttgart",
            "Eintracht Frankfurt": "Frankfurt am Main",
            "FC Augsburg": "Augsburg",
            "FC Bayern München": "München",
            "VfL Wolfsburg": "Wolfsburg",
            "FC Schalke 04": "Gelsenkirchen",
            "SC Paderborn 07": "Paderborn",
            "SV 07 Elversberg": "Neunkirchen",
        }

        hometown = team_to_city.get(team_name)
        team, created = Team.objects.get_or_create(
            name=team_name,
            defaults={"hometown": hometown or "Unknown"},
        )
        if not created and hometown and team.hometown != hometown:
            team.hometown = hometown
            team.save(update_fields=["hometown"])
        return team
