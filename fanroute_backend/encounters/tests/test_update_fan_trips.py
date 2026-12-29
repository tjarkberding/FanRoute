from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest.mock import MagicMock, patch

import requests
from django.core.management import call_command, CommandError
from django.db import connection
from django.test import TransactionTestCase, override_settings

from football.models import Match
from transport.models import JourneySearch, Trip
from transport.tests.fake_transitous import FakeTransitous, itinerary


def match_data(match_id, kickoff, group):
    return {
        "matchID": match_id,
        "matchDateTime": kickoff,
        "group": {"groupOrderID": group},
        "team1": {"teamName": "FC Bayern München"},
        "team2": {"teamName": "Eintracht Frankfurt"},
    }


class UpdateFanTripsTests(TransactionTestCase):
    now = datetime(2027, 1, 5, 18, 0, tzinfo=timezone.utc)

    def run_update(self, matches, transitous, now=None, force=False, football_error=None):
        football = MagicMock()
        football.json.return_value = matches
        football.raise_for_status.side_effect = football_error
        football_requests = []

        def request(url, **kwargs):
            self.assertFalse(connection.in_atomic_block)
            if "openligadb" in url:
                football_requests.append(url)
                return football
            return transitous(url, **kwargs)

        output, errors = StringIO(), StringIO()
        with (
            patch("requests.get", side_effect=request),
            patch("django.utils.timezone.now", return_value=now or self.now),
        ):
            call_command("update_fan_trips", force=force, stdout=output, stderr=errors)
        return output.getvalue(), errors.getvalue(), football_requests

    def test_next_midweek_matchday_creates_both_directions(self):
        matches = [
            match_data(1, "2027-01-05T18:30:00", 16),
            match_data(2, "2027-01-06T20:30:00", 16),
            match_data(3, "2027-01-09T15:30:00", 17),
        ]
        transitous = FakeTransitous()
        output, _, _ = self.run_update(matches, transitous)

        self.assertEqual(Trip.objects.count(), 2)
        self.assertEqual(set(Trip.objects.values_list("match__external_id", flat=True)), {2})
        self.assertEqual(
            set(Trip.objects.values_list("origin", "destination")),
            {("Frankfurt am Main", "München"), ("München", "Frankfurt am Main")},
        )
        self.assertEqual(len(transitous.params_for("/v6/plan")), 2)
        self.assertIn("updated: 2", output)

    def test_outbound_window_includes_both_ends_and_all_options(self):
        arrivals = [
            "2027-01-06T15:29:59Z", "2027-01-06T15:30:00Z",
            "2027-01-06T16:30:00Z", "2027-01-06T17:30:00Z",
            "2027-01-06T18:30:00Z", "2027-01-06T19:30:00Z",
            "2027-01-06T19:30:01Z",
        ]
        itineraries = [
            itinerary(start="2027-01-06T12:00:00Z", end=end, train=f"ICE {i}")
            for i, end in enumerate(arrivals)
        ]
        transitous = FakeTransitous(itineraries)
        self.run_update([match_data(2, "2027-01-06T20:30:00", 16)], transitous)

        outbound = Trip.objects.get(direction=Trip.Direction.OUTBOUND)
        self.assertEqual(outbound.journeys.count(), 5)
        self.assertEqual(
            set(outbound.journeys.values_list("arrival_time", flat=True)),
            {datetime.fromisoformat(time.replace("Z", "+00:00")) for time in arrivals[1:-1]},
        )
        plans = transitous.params_for("/v6/plan")
        self.assertEqual([p["numItineraries"] for p in plans], [30, 30])
        self.assertEqual([p["arriveBy"] for p in plans], ["true", "false"])
        self.assertEqual([p["time"] for p in plans], [
            "2027-01-06T20:30:00+01:00", "2027-01-06T23:00:00+01:00",
        ])
        self.assertEqual(plans[0]["fromPlace"], plans[1]["toPlace"])
        self.assertEqual(plans[0]["toPlace"], plans[1]["fromPlace"])

    def test_return_window_includes_both_ends_and_all_options(self):
        departures = [
            "2027-01-06T21:59:59Z", "2027-01-06T22:00:00Z",
            "2027-01-06T23:00:00Z", "2027-01-07T00:00:00Z",
            "2027-01-07T01:00:00Z", "2027-01-07T02:00:00Z",
            "2027-01-07T02:00:01Z",
        ]
        itineraries = [
            itinerary(start=start, end="2027-01-07T05:00:00Z", train=f"RE {i}")
            for i, start in enumerate(departures)
        ]
        transitous = FakeTransitous(itineraries)
        self.run_update([match_data(2, "2027-01-06T20:30:00", 16)], transitous)
        home = Trip.objects.get(direction=Trip.Direction.RETURN)
        self.assertEqual(home.journeys.count(), 5)
        self.assertEqual(
            set(home.journeys.values_list("departure_time", flat=True)),
            {datetime.fromisoformat(time.replace("Z", "+00:00")) for time in departures[1:-1]},
        )

    def test_recent_empty_search_is_reused(self):
        matches = [match_data(2, "2027-01-06T20:30:00", 16)]
        transitous = FakeTransitous()
        self.run_update(matches, transitous)
        output, _, _ = self.run_update(matches, transitous, now=self.now + timedelta(hours=1))
        self.assertIn("reused: 2", output)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 2)
        self.assertEqual(JourneySearch.objects.count(), 2)

    def test_empty_search_refreshes_after_24_hours(self):
        matches = [match_data(2, "2027-01-06T20:30:00", 16)]
        transitous = FakeTransitous()
        self.run_update(matches, transitous)
        self.run_update(matches, transitous, now=self.now + timedelta(hours=24))
        self.assertEqual(len(transitous.params_for("/v6/plan")), 4)

    def test_force_refreshes_empty_search(self):
        matches = [match_data(2, "2027-01-06T20:30:00", 16)]
        transitous = FakeTransitous()
        self.run_update(matches, transitous)
        self.run_update(matches, transitous, now=self.now + timedelta(hours=1), force=True)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 4)

    def test_reschedule_refreshes_search_and_trip_date(self):
        matches = [match_data(2, "2027-01-06T20:30:00", 16)]
        transitous = FakeTransitous()
        self.run_update(matches, transitous)
        matches[0]["matchDateTime"] = "2027-01-07T00:30:00"
        self.run_update(matches, transitous, now=self.now + timedelta(hours=1))
        self.assertEqual(len(transitous.params_for("/v6/plan")), 4)
        self.assertEqual(set(Trip.objects.values_list("travel_date", flat=True)), {
            datetime(2027, 1, 7).date()
        })

    def test_return_window_uses_elapsed_time_across_spring_clock_change(self):
        transitous = FakeTransitous([itinerary(
            start="2027-03-28T02:00:00Z", end="2027-03-28T05:00:00Z"
        )])
        self.run_update(
            [match_data(2, "2027-03-27T20:30:00", 26)], transitous,
            now=datetime(2027, 3, 26, tzinfo=timezone.utc),
        )
        self.assertEqual(Trip.objects.get(direction=Trip.Direction.RETURN).journeys.count(), 1)

    def test_search_age_starts_when_request_finishes(self):
        start = self.now
        finished = start + timedelta(minutes=10)
        transitous = FakeTransitous()
        football = MagicMock()
        football.json.return_value = [match_data(2, "2027-01-06T20:30:00", 16)]

        def request(url, **kwargs):
            if "openligadb" in url:
                return football
            result = transitous(url, **kwargs)
            if url.endswith("/v6/plan"):
                clock.return_value = finished
            return result

        with patch("requests.get", side_effect=request), patch(
            "django.utils.timezone.now", return_value=start
        ) as clock:
            call_command("update_fan_trips", stdout=StringIO())
        self.assertEqual(set(Trip.objects.values_list("searched_at", flat=True)), {finished})
        output, _, _ = self.run_update(
            football.json.return_value, transitous, now=start + timedelta(hours=24)
        )
        self.assertIn("reused: 2", output)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 2)

    def test_failed_search_preserves_options_and_retries_other_direction(self):
        matches = [match_data(2, "2027-01-06T20:30:00", 16)]
        transitous = FakeTransitous([itinerary(
            start="2027-01-06T12:00:00Z", end="2027-01-06T17:00:00Z"
        )])
        self.run_update(matches, transitous)
        trip = Trip.objects.get(direction=Trip.Direction.OUTBOUND)
        journeys = set(trip.journeys.all())
        self.assertEqual(len(journeys), 1)

        class FailFirstPlan(FakeTransitous):
            def __call__(self, url, params=None, **kwargs):
                if url.endswith("/v6/plan") and params["arriveBy"] == "true":
                    raise requests.ConnectionError("offline")
                return super().__call__(url, params=params, **kwargs)

        failing = FailFirstPlan()
        output, errors, _ = self.run_update(matches, failing, force=True)
        self.assertIn("failed: 1", output)
        self.assertIn("updated: 1", output)
        self.assertIn("offline", errors)
        trip.refresh_from_db()
        self.assertIsNone(trip.searched_at)
        self.assertEqual(set(trip.journeys.all()), journeys)
        self.run_update(matches, transitous)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 3)

    @override_settings(FAN_TRIPS_LEAGUE="bl2")
    def test_end_of_season_and_league_setting(self):
        output, _, urls = self.run_update(
            [match_data(1, "2027-01-05T18:30:00", 16)], FakeTransitous()
        )
        self.assertIn("No future matches", output)
        self.assertIn("/bl2/2026", urls[0])
        self.assertEqual(Trip.objects.count(), 0)

    def test_football_failure_changes_nothing(self):
        transitous = FakeTransitous()
        with self.assertRaisesMessage(CommandError, "OpenLigaDB request failed"):
            self.run_update([], transitous, football_error=requests.HTTPError("offline"))
        self.assertFalse(Match.objects.exists())
        self.assertFalse(transitous.requests)

    def test_unknown_hometown_skips_both_trips(self):
        match = match_data(1, "2027-01-06T20:30:00", 16)
        match["team2"]["teamName"] = "Unknown FC"
        transitous = FakeTransitous()
        output, errors, _ = self.run_update([match], transitous)
        self.assertIn("skipped: 2", output)
        self.assertIn("Unknown hometown", errors)
        self.assertFalse(Trip.objects.exists())
        self.assertFalse(transitous.requests)

    def test_malformed_itinerary_fails_one_trip_and_later_matches_continue(self):
        matches = [match_data(i, "2027-01-06T20:30:00", 16) for i in range(1, 4)]
        valid = itinerary(start="2027-01-06T12:00:00Z", end="2027-01-06T17:00:00Z")
        self.run_update(matches, FakeTransitous([valid]))
        trip = Trip.objects.get(match__external_id=1, direction=Trip.Direction.OUTBOUND)
        old_ids = set(trip.journeys.values_list("pk", flat=True))
        bad = itinerary()
        del bad["legs"][0]["from"]

        class BadFirstPlan(FakeTransitous):
            def __call__(self, url, params=None, **kwargs):
                result = super().__call__(url, params=params, **kwargs)
                if url.endswith("/v6/plan") and len(self.params_for("/v6/plan")) == 1:
                    result.json.return_value = {"itineraries": [bad]}
                return result

        transitous = BadFirstPlan()
        output, _, _ = self.run_update(matches, transitous, force=True)
        self.assertIn("failed: 1", output)
        self.assertIn("updated: 5", output)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 6)
        trip.refresh_from_db()
        self.assertIsNone(trip.searched_at)
        self.assertEqual(set(trip.journeys.values_list("pk", flat=True)), old_ids)

    def test_null_station_name_fails_one_trip_and_later_matches_continue(self):
        matches = [match_data(i, "2027-01-06T20:30:00", 16) for i in range(1, 4)]
        valid = itinerary(start="2027-01-06T12:00:00Z", end="2027-01-06T17:00:00Z")
        self.run_update(matches, FakeTransitous([valid]))
        trip = Trip.objects.get(match__external_id=1, direction=Trip.Direction.OUTBOUND)
        old_ids = set(trip.journeys.values_list("pk", flat=True))
        bad = itinerary()
        bad["legs"][0]["from"] = {"stopId": "new-invalid-station", "name": None}

        class BadFirstPlan(FakeTransitous):
            def __call__(self, url, params=None, **kwargs):
                result = super().__call__(url, params=params, **kwargs)
                if url.endswith("/v6/plan") and len(self.params_for("/v6/plan")) == 1:
                    result.json.return_value = {"itineraries": [bad]}
                return result

        transitous = BadFirstPlan()
        output, _, _ = self.run_update(matches, transitous, force=True)
        self.assertIn("failed: 1", output)
        self.assertIn("updated: 5", output)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 6)
        trip.refresh_from_db()
        self.assertIsNone(trip.searched_at)
        self.assertEqual(set(trip.journeys.values_list("pk", flat=True)), old_ids)

    def test_missing_itineraries_preserves_options_and_retries(self):
        matches = [match_data(2, "2027-01-06T20:30:00", 16)]
        self.run_update(matches, FakeTransitous([itinerary(
            start="2027-01-06T12:00:00Z", end="2027-01-06T17:00:00Z"
        )]))
        trip = Trip.objects.get(direction=Trip.Direction.OUTBOUND)
        old_ids = set(trip.journeys.values_list("pk", flat=True))

        class MissingItineraries(FakeTransitous):
            def __call__(self, url, params=None, **kwargs):
                result = super().__call__(url, params=params, **kwargs)
                if url.endswith("/v6/plan") and params["arriveBy"] == "true":
                    result.json.return_value = {}
                return result

        output, _, _ = self.run_update(matches, MissingItineraries(), force=True)
        trip.refresh_from_db()
        self.assertIn("failed: 1", output)
        self.assertIsNone(trip.searched_at)
        self.assertEqual(set(trip.journeys.values_list("pk", flat=True)), old_ids)
        transitous = FakeTransitous()
        self.run_update(matches, transitous)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 1)

    def test_postponed_match_outside_selected_round_is_reconciled_without_search(self):
        previous = [match_data(1, "2027-01-06T20:30:00", 16)]
        self.run_update(previous, FakeTransitous([itinerary(
            start="2027-01-06T12:00:00Z", end="2027-01-06T17:00:00Z"
        )]))
        postponed = match_data(1, "2027-02-02T20:30:00", 16)
        upcoming = match_data(2, "2027-01-09T15:30:00", 17)
        transitous = FakeTransitous()
        _, _, urls = self.run_update([postponed, upcoming], transitous)
        match = Match.objects.get(external_id=1)
        self.assertEqual(match.kickoff, datetime(2027, 2, 2, 19, 30, tzinfo=timezone.utc))
        for trip in match.trips.all():
            self.assertEqual(trip.travel_date.isoformat(), "2027-02-02")
            self.assertFalse(trip.journeys.exists())
            self.assertIsNone(trip.searched_at)
        self.assertEqual(len(urls), 1)
        self.assertEqual(len(transitous.params_for("/v6/plan")), 2)

    def test_football_timeout_changes_nothing(self):
        with patch("requests.get", side_effect=requests.Timeout("timed out")) as get:
            with self.assertRaisesMessage(CommandError, "OpenLigaDB request failed"):
                call_command("update_fan_trips", stdout=StringIO())
        self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.kwargs["timeout"], 10)
        self.assertFalse(Match.objects.exists())

    def test_postponed_match_is_reconciled_without_a_selected_matchday(self):
        self.run_update([match_data(1, "2027-01-06T20:30:00", 16)], FakeTransitous())
        match = match_data(1, "2027-02-02T20:30:00", 16)
        match["group"] = None
        transitous = FakeTransitous()
        output, _, urls = self.run_update([match], transitous)
        self.assertIn("No future matches", output)
        self.assertEqual(Match.objects.get(external_id=1).kickoff,
                         datetime(2027, 2, 2, 19, 30, tzinfo=timezone.utc))
        self.assertEqual(set(Trip.objects.values_list("travel_date", flat=True)), {
            datetime(2027, 2, 2).date()
        })
        self.assertEqual(len(urls), 1)
        self.assertFalse(transitous.requests)

    def test_postponed_same_day_preserves_options_and_search_time(self):
        self.run_update([match_data(1, "2027-01-06T20:30:00", 16)], FakeTransitous([itinerary(
            start="2027-01-06T12:00:00Z", end="2027-01-06T17:00:00Z"
        )]))
        trip = Trip.objects.get(direction=Trip.Direction.OUTBOUND)
        old_ids = set(trip.journeys.values_list("pk", flat=True))
        old_searched = trip.searched_at
        matches = [
            match_data(1, "2027-01-06T22:30:00", 16),
            match_data(2, "2027-01-06T19:00:00", 17),
        ]
        self.run_update(matches, FakeTransitous())
        trip.refresh_from_db()
        self.assertEqual(set(trip.journeys.values_list("pk", flat=True)), old_ids)
        self.assertEqual(trip.searched_at, old_searched)
        self.assertEqual(Match.objects.get(external_id=1).kickoff.hour, 21)

    def test_past_trips_are_not_reconciled(self):
        self.run_update([match_data(1, "2027-01-06T20:30:00", 16)], FakeTransitous())
        postponed = match_data(1, "2027-02-02T20:30:00", 16)
        postponed["group"] = None
        self.run_update([postponed], FakeTransitous(),
                        now=datetime(2027, 1, 8, tzinfo=timezone.utc))
        self.assertEqual(Match.objects.get(external_id=1).kickoff,
                         datetime(2027, 1, 6, 19, 30, tzinfo=timezone.utc))
        self.assertEqual(set(Trip.objects.values_list("travel_date", flat=True)), {
            datetime(2027, 1, 6).date()
        })
