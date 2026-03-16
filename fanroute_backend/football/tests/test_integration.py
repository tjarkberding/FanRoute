from datetime import date
from unittest import skip

from django.test import TestCase

from football.services.matches import FootballService


class FootballIntegrationTestCase(TestCase):
    """
    Integration tests that make real API calls to OpenLigaDB.

    These tests are slower and depend on external services.
    They verify that the API contract hasn't changed.

    Run these tests explicitly with:
        python manage.py test football.tests.test_integration

    Or skip them with:
        @skip("Integration test - runs real API calls")
    """

    def setUp(self):
        self.service = FootballService()

    @skip("Integration test - makes real API call to OpenLigaDB")
    def test_real_api_call_bundesliga_past_date(self):
        """
        Test real API call to OpenLigaDB for Bundesliga.
        Uses a past date to ensure stable test results.

        NOTE: This test makes a real network request and may fail if:
        - The API is down
        - The network is unavailable
        - The API response format has changed
        """
        # Use a date from past season with known matches
        # Bundesliga typically has matches on Saturdays
        test_date = date(2024, 8, 24)  # First matchday of 2024/2025 season

        try:
            matches = self.service.get_league_matches(test_date, "bl1")

            # Verify we got some matches back
            self.assertIsInstance(matches, list)

            # If matches exist for this date, verify structure
            if len(matches) > 0:
                match = matches[0]

                # Verify required fields are present
                self.assertIn("id", match)
                self.assertIn("home_team", match)
                self.assertIn("away_team", match)
                self.assertIn("kickoff", match)

                # Verify field types
                self.assertIsInstance(match["id"], int)
                self.assertIsInstance(match["home_team"], str)
                self.assertIsInstance(match["away_team"], str)
                self.assertIsInstance(match["kickoff"], str)

                # Verify teams are not empty
                self.assertTrue(len(match["home_team"]) > 0)
                self.assertTrue(len(match["away_team"]) > 0)

                # Verify kickoff format (ISO 8601-like)
                self.assertTrue(match["kickoff"].startswith("2024-08-24"))

                print(f"✓ Integration test passed: Retrieved {len(matches)} match(es)")
                for m in matches:
                    print(f"  - {m['home_team']} vs {m['away_team']} at {m['kickoff']}")

        except Exception as e:
            self.fail(f"Integration test failed with error: {str(e)}")

    @skip("Integration test - makes real API call to OpenLigaDB")
    def test_real_api_response_structure(self):
        """
        Test that OpenLigaDB API response structure is as expected.
        This helps catch API contract changes.

        NOTE: This test makes a real network request.
        """
        # Use 2024/2025 season
        test_date = date(2024, 9, 14)  # Known matchday

        try:
            matches = self.service.get_league_matches(test_date, "bl1")

            # Verify response is a list
            self.assertIsInstance(matches, list)

            # If we have matches, verify structure in detail
            if len(matches) > 0:
                match = matches[0]

                # Verify all expected keys exist
                expected_keys = {"id", "home_team", "away_team", "kickoff"}
                actual_keys = set(match.keys())

                self.assertEqual(
                    expected_keys,
                    actual_keys,
                    f"API response structure changed. Expected {expected_keys}, got {actual_keys}",
                )

                print(f"✓ API structure test passed: Response has expected fields")

        except Exception as e:
            self.fail(f"Integration test failed with error: {str(e)}")

    @skip("Integration test - makes real API call to OpenLigaDB")
    def test_real_api_season_year_calculation(self):
        """
        Test that season year calculation works with real API.
        Verifies the _get_year_of_season_start logic against actual API.

        NOTE: This test makes real network requests.
        """
        # Test with date in first half of calendar year (should use previous year)
        date_first_half = date(2025, 3, 15)
        expected_season_first = 2024

        # Test with date in second half of calendar year (should use current year)
        date_second_half = date(2024, 9, 1)
        expected_season_second = 2024

        try:
            # First half test
            calculated_season = self.service._get_year_of_season_start(date_first_half)
            self.assertEqual(calculated_season, expected_season_first)

            # Try to fetch matches for this season (may or may not have matches on this date)
            matches = self.service.get_league_matches(date_first_half, "bl1")
            self.assertIsInstance(matches, list)

            # Second half test
            calculated_season = self.service._get_year_of_season_start(date_second_half)
            self.assertEqual(calculated_season, expected_season_second)

            matches = self.service.get_league_matches(date_second_half, "bl1")
            self.assertIsInstance(matches, list)

            print(f"✓ Season calculation test passed")

        except Exception as e:
            self.fail(f"Integration test failed with error: {str(e)}")


# Helper to run only integration tests:
# python manage.py test football.tests.test_integration

# To run integration tests without skipping, remove the @skip decorators or use:
# python manage.py test football.tests.test_integration --tag=integration

# To run only non-integration tests:
# python manage.py test football.tests.test_football_service football.tests.test_match_mapper
