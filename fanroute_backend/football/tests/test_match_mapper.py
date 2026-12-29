from datetime import datetime, timedelta, timezone

from django.test import TestCase

from football.models import Team, Match
from football.services.mapper import MatchMapper


class MatchMapperTestCase(TestCase):
    """
    Unit tests for MatchMapper with database operations.
    Uses Django TestCase which provides database isolation.
    """

    def setUp(self):
        self.mapper = MatchMapper()

    def test_save_match_creates_new_match_and_teams(self):
        """Test that a new match and its teams are created correctly."""
        api_data = {
            "id": 12345,
            "home_team": "FC Bayern München",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
        }

        # Verify no matches or teams exist initially
        self.assertEqual(Match.objects.count(), 0)
        self.assertEqual(Team.objects.count(), 0)

        match = self.mapper.save_match(api_data)

        # Verify match was created
        self.assertIsNotNone(match)
        self.assertEqual(match.external_id, 12345)
        self.assertEqual(match.home_team.name, "FC Bayern München")
        self.assertEqual(match.away_team.name, "Borussia Dortmund")
        # Verify kickoff is set
        self.assertIsNotNone(match.kickoff)

        # Verify teams were created
        self.assertEqual(Match.objects.count(), 1)
        self.assertEqual(Team.objects.count(), 2)

    def test_save_match_returns_existing_match(self):
        """Test that calling save_match twice returns the same match (idempotency)."""
        api_data = {
            "id": 12345,
            "home_team": "FC Bayern München",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
        }

        # Create match first time
        match1 = self.mapper.save_match(api_data)
        initial_match_count = Match.objects.count()
        initial_team_count = Team.objects.count()

        # Create match second time
        match2 = self.mapper.save_match(api_data)

        # Verify same match instance was returned
        self.assertEqual(match1.id, match2.id)
        self.assertEqual(match1.external_id, match2.external_id)

        # Verify no additional matches or teams were created
        self.assertEqual(Match.objects.count(), initial_match_count)
        self.assertEqual(Team.objects.count(), initial_team_count)

    def test_save_match_updates_existing_kickoff(self):
        api_data = {
            "id": 12345,
            "home_team": "FC Bayern München",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, 15, 30, tzinfo=timezone(timedelta(hours=1))),
        }
        self.mapper.save_match(api_data)

        api_data["kickoff"] = datetime(2026, 3, 16, 20, 30, tzinfo=timezone(timedelta(hours=1)))
        match = self.mapper.save_match(api_data)
        match.refresh_from_db()

        self.assertEqual(match.kickoff.isoformat(), "2026-03-16T19:30:00+00:00")

    def test_save_match_does_not_replace_existing_teams(self):
        data = {
            "id": 12345,
            "home_team": "FC Bayern München",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, tzinfo=timezone.utc),
        }
        match = self.mapper.save_match(data)
        original_teams = (match.home_team_id, match.away_team_id)
        data.update(home_team="RB Leipzig", away_team="FC St. Pauli")
        match = self.mapper.save_match(data)
        self.assertEqual((match.home_team_id, match.away_team_id), original_teams)

    def test_save_match_accesses_location_via_home_team(self):
        """Test that match location can be accessed via home_team.hometown."""
        api_data = {
            "id": 12345,
            "home_team": "FC Bayern München",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
        }

        match = self.mapper.save_match(api_data)

        # Verify location is accessible via home_team
        self.assertEqual(match.home_team.hometown, "München")

        # Verify we can get location through relationship (no redundant field needed)
        location = match.home_team.hometown
        self.assertIsNotNone(location)
        self.assertIsInstance(location, str)

    def test_save_team_known_bundesliga_team(self):
        """Test that known Bundesliga teams get correct hometown from mapping."""
        test_cases = [
            ("FC Bayern München", "München"),
            ("Borussia Dortmund", "Dortmund"),
            ("RB Leipzig", "Leipzig"),
            ("Bayer 04 Leverkusen", "Leverkusen"),
            ("Eintracht Frankfurt", "Frankfurt am Main"),
            ("VfL Wolfsburg", "Wolfsburg"),
            ("FC Schalke 04", "Gelsenkirchen"),
            ("SC Paderborn 07", "Paderborn"),
            ("SV 07 Elversberg", "Neunkirchen"),
        ]

        for team_name, expected_city in test_cases:
            team = self.mapper._save_team(team_name)

            self.assertEqual(team.name, team_name)
            self.assertEqual(team.hometown, expected_city)

    def test_save_team_unknown_team(self):
        """Test that unknown teams get 'Unknown' as hometown."""
        team = self.mapper._save_team("Unknown Football Club")

        self.assertEqual(team.name, "Unknown Football Club")
        self.assertEqual(team.hometown, "Unknown")

    def test_save_match_corrects_saved_hometown(self):
        team = Team.objects.create(name="FC Schalke 04", hometown="Unknown")

        match = self.mapper.save_match({
            "id": 12345,
            "home_team": "FC Schalke 04",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
        })
        self.assertEqual(match.home_team_id, team.id)
        team.refresh_from_db()

        self.assertEqual(team.hometown, "Gelsenkirchen")

    def test_save_match_preserves_known_hometown_when_unmapped(self):
        team = Team.objects.create(name="Unknown Football Club", hometown="Known City")

        match = self.mapper.save_match({
            "id": 12345,
            "home_team": "Unknown Football Club",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
        })
        self.assertEqual(match.home_team_id, team.id)
        team.refresh_from_db()

        self.assertEqual(team.hometown, "Known City")

    def test_save_team_idempotent(self):
        """Test that calling save_team multiple times returns same team."""
        team_name = "FC Bayern München"

        team1 = self.mapper._save_team(team_name)
        initial_count = Team.objects.count()

        team2 = self.mapper._save_team(team_name)

        # Verify same team instance
        self.assertEqual(team1.id, team2.id)
        self.assertEqual(team1.name, team2.name)

        # Verify no additional team was created
        self.assertEqual(Team.objects.count(), initial_count)

    def test_save_match_with_same_team_twice(self):
        """Test creating a match where home and away team are different but share team pool."""
        api_data1 = {
            "id": 1,
            "home_team": "FC Bayern München",
            "away_team": "Borussia Dortmund",
            "kickoff": datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
        }

        api_data2 = {
            "id": 2,
            "home_team": "Borussia Dortmund",
            "away_team": "FC Bayern München",
            "kickoff": datetime(2026, 3, 22, 15, 30, tzinfo=timezone.utc),
        }

        match1 = self.mapper.save_match(api_data1)
        match2 = self.mapper.save_match(api_data2)

        # Verify two matches created
        self.assertEqual(Match.objects.count(), 2)

        # Verify only two teams created (reused)
        self.assertEqual(Team.objects.count(), 2)

        # Verify teams are correctly assigned (swapped roles)
        self.assertEqual(match1.home_team.name, "FC Bayern München")
        self.assertEqual(match1.away_team.name, "Borussia Dortmund")
        self.assertEqual(match2.home_team.name, "Borussia Dortmund")
        self.assertEqual(match2.away_team.name, "FC Bayern München")

        # Verify teams are same instances (reused)
        self.assertEqual(match1.home_team.id, match2.away_team.id)
        self.assertEqual(match1.away_team.id, match2.home_team.id)

    def test_all_bundesliga_teams_have_mappings(self):
        """Test that all teams in the mapping dictionary are properly configured."""
        # Get all teams from the mapper's internal mapping
        team_names = [
            "Borussia Dortmund",
            "Borussia Mönchengladbach",
            "SC Freiburg",
            "Hamburger SV",
            "SV Werder Bremen",
            "TSG Hoffenheim",
            "1. FC Union Berlin",
            "1. FSV Mainz 05",
            "FC St. Pauli",
            "RB Leipzig",
            "1. FC Heidenheim 1846",
            "1. FC Köln",
            "Bayer 04 Leverkusen",
            "VfB Stuttgart",
            "Eintracht Frankfurt",
            "FC Augsburg",
            "FC Bayern München",
            "VfL Wolfsburg",
            "FC Schalke 04",
            "SC Paderborn 07",
            "SV 07 Elversberg",
        ]

        for team_name in team_names:
            team = self.mapper._save_team(team_name)

            # Verify team has a valid hometown (not 'Unknown')
            self.assertNotEqual(
                team.hometown, "Unknown", f"{team_name} should have a mapped hometown"
            )
            self.assertTrue(
                len(team.hometown) > 0, f"{team_name} should have a non-empty hometown"
            )
