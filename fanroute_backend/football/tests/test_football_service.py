from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

import requests
from django.test import TestCase

from football.services.mapper import MatchMapper
from football.services.matches import FootballService


class FootballServiceTestCase(TestCase):
    """
    Unit tests for FootballService with mocked API calls.
    All requests to OpenLigaDB are mocked to avoid network dependency.
    """

    def setUp(self):
        self.service = FootballService()

    def test_get_league_matches_filters_by_date_correctly(self):
        """Test that only matches on the specified date are returned."""
        mock_response_data = [
            {
                "matchID": 1,
                "matchDateTime": "2026-03-15T15:30:00",
                "team1": {"teamName": "Bayern München"},
                "team2": {"teamName": "Borussia Dortmund"},
            },
            {
                "matchID": 2,
                "matchDateTime": "2026-03-15T18:30:00",
                "team1": {"teamName": "RB Leipzig"},
                "team2": {"teamName": "Bayer Leverkusen"},
            },
            {
                "matchID": 3,
                "matchDateTime": "2026-03-16T15:30:00",
                "team1": {"teamName": "Wolfsburg"},
                "team2": {"teamName": "Stuttgart"},
            },
        ]

        with patch("football.services.matches.requests.get") as mock_get:
            mock_get.return_value = MagicMock(json=lambda: mock_response_data)
            mock_get.return_value.raise_for_status = lambda: None

            matches = self.service.get_league_matches(date(2026, 3, 15), "bl1")

            self.assertEqual(len(matches), 2)
            self.assertEqual(matches[0]["id"], 1)
            self.assertEqual(matches[0]["home_team"], "Bayern München")
            self.assertEqual(matches[0]["away_team"], "Borussia Dortmund")
            self.assertEqual(
                matches[0]["kickoff"],
                datetime(2026, 3, 15, 15, 30, tzinfo=timezone(timedelta(hours=1))),
            )
            self.assertEqual(matches[1]["id"], 2)

    def test_get_league_matches_returns_empty_when_no_matches_on_date(self):
        """Test that empty list is returned when no matches match the date."""
        mock_response_data = [
            {
                "matchID": 1,
                "matchDateTime": "2026-03-16T15:30:00",
                "team1": {"teamName": "Bayern München"},
                "team2": {"teamName": "Borussia Dortmund"},
            }
        ]

        with patch("football.services.matches.requests.get") as mock_get:
            mock_get.return_value = MagicMock(json=lambda: mock_response_data)
            mock_get.return_value.raise_for_status = lambda: None

            matches = self.service.get_league_matches(date(2026, 3, 15), "bl1")

            self.assertEqual(len(matches), 0)

    def test_get_league_matches_handles_api_error(self):
        """Test that API errors are properly raised."""
        with patch("football.services.matches.requests.get") as mock_get:
            mock_get.return_value.raise_for_status.side_effect = requests.HTTPError("API Error")

            with self.assertRaises(requests.HTTPError):
                self.service.get_league_matches(date(2026, 3, 15), "bl1")

    def test_get_year_of_season_start_before_july(self):
        """Test that dates before July return previous year as season start."""
        # January should return previous year
        self.assertEqual(
            self.service._get_year_of_season_start(date(2026, 1, 15)), 2025
        )
        # June should return previous year
        self.assertEqual(
            self.service._get_year_of_season_start(date(2026, 6, 30)), 2025
        )

    def test_get_year_of_season_start_after_july(self):
        """Test that dates from July onwards return current year as season start."""
        # July should return current year
        self.assertEqual(self.service._get_year_of_season_start(date(2026, 7, 1)), 2026)
        # December should return current year
        self.assertEqual(
            self.service._get_year_of_season_start(date(2026, 12, 31)), 2026
        )

    def test_get_league_matches_correct_url_construction(self):
        """Test that the correct API URL is constructed with proper parameters."""
        mock_response_data = []

        with patch("football.services.matches.requests.get") as mock_get:
            mock_get.return_value = MagicMock(json=lambda: mock_response_data)
            mock_get.return_value.raise_for_status = lambda: None

            self.service.get_league_matches(date(2026, 3, 15), "bl1")

            # Verify the URL was constructed correctly
            # March 2026 should use season 2025 (before July)
            expected_url = "https://api.openligadb.de//getmatchdata/bl1/2025"
            mock_get.assert_called_once_with(expected_url, params={}, timeout=10)

    def test_get_league_matches_extracts_correct_fields(self):
        """Test that all required fields are correctly extracted from API response."""
        mock_response_data = [
            {
                "matchID": 12345,
                "matchDateTime": "2026-03-15T20:30:00",
                "team1": {"teamName": "Home Team FC"},
                "team2": {"teamName": "Away Team United"},
                "extraField": "should be ignored",
            }
        ]

        with patch("football.services.matches.requests.get") as mock_get:
            mock_get.return_value = MagicMock(json=lambda: mock_response_data)
            mock_get.return_value.raise_for_status = lambda: None

            matches = self.service.get_league_matches(date(2026, 3, 15), "bl1")

            self.assertEqual(len(matches), 1)
            match = matches[0]

            # Verify all expected fields are present
            self.assertIn("id", match)
            self.assertIn("home_team", match)
            self.assertIn("away_team", match)
            self.assertIn("kickoff", match)

            # Verify values are correct
            self.assertEqual(match["id"], 12345)
            self.assertEqual(match["home_team"], "Home Team FC")
            self.assertEqual(match["away_team"], "Away Team United")
            self.assertEqual(
                match["kickoff"],
                datetime(2026, 3, 15, 20, 30, tzinfo=timezone(timedelta(hours=1))),
            )

            # Verify extra fields are not included
            self.assertNotIn("extraField", match)

    def test_get_league_matches_uses_summer_time_for_kickoff(self):
        mock_response_data = [
            {
                "matchID": 12345,
                "matchDateTime": "2026-07-15T20:30:00",
                "team1": {"teamName": "Home Team FC"},
                "team2": {"teamName": "Away Team United"},
            }
        ]

        with patch("football.services.matches.requests.get") as mock_get:
            mock_get.return_value = MagicMock(json=lambda: mock_response_data)
            mock_get.return_value.raise_for_status = lambda: None

            matches = self.service.get_league_matches(date(2026, 7, 15), "bl1")

        self.assertEqual(
            matches[0]["kickoff"],
            datetime(2026, 7, 15, 20, 30, tzinfo=timezone(timedelta(hours=2))),
        )

    def test_fetched_kickoffs_are_saved_in_utc(self):
        test_cases = [
            (
                date(2027, 1, 9), "2027-01-09T15:30:00",
                datetime(2027, 1, 9, 14, 30, tzinfo=timezone.utc),
            ),
            (
                date(2026, 8, 29), "2026-08-29T15:30:00",
                datetime(2026, 8, 29, 13, 30, tzinfo=timezone.utc),
            ),
        ]
        mapper = MatchMapper()
        for match_id, (match_date, local_kickoff, expected_kickoff) in enumerate(test_cases, 1):
            with self.subTest(match_date=match_date):
                response_data = [{
                    "matchID": match_id,
                    "matchDateTime": local_kickoff,
                    "team1": {"teamName": "FC Bayern München"},
                    "team2": {"teamName": "Borussia Dortmund"},
                }]
                with patch("football.services.matches.requests.get") as mock_get:
                    mock_get.return_value.json.return_value = response_data
                    match_data = self.service.get_league_matches(match_date, "bl1")[0]

                match = mapper.save_match(match_data)
                self.assertIsInstance(match.kickoff, datetime)
                self.assertEqual(match.kickoff, expected_kickoff)
                match.refresh_from_db()
                self.assertEqual(match.kickoff, expected_kickoff)

                saved_match = mapper.save_match(match_data)
                self.assertEqual(saved_match.pk, match.pk)
                self.assertIsInstance(saved_match.kickoff, datetime)
                self.assertEqual(saved_match.kickoff, expected_kickoff)
                saved_match.refresh_from_db()
                self.assertEqual(saved_match.kickoff, expected_kickoff)

    def test_get_league_matches_handles_missing_fields_gracefully(self):
        """Test that missing fields in API response are handled (return None)."""
        mock_response_data = [
            {
                "matchDateTime": "2026-03-15T15:30:00",
                # Missing matchID, team1, team2
            }
        ]

        with patch("football.services.matches.requests.get") as mock_get:
            mock_get.return_value = MagicMock(json=lambda: mock_response_data)
            mock_get.return_value.raise_for_status = lambda: None

            matches = self.service.get_league_matches(date(2026, 3, 15), "bl1")

            self.assertEqual(len(matches), 1)
            match = matches[0]

            # Should handle missing fields gracefully with None
            self.assertIsNone(match["id"])
            self.assertIsNone(match["home_team"])
            self.assertIsNone(match["away_team"])
