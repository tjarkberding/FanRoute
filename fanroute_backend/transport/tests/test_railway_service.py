from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from transport.models import Journey
from transport.services.railway import MalformedTransitousResponse, RailwayService
from transport.tests.fake_transitous import (
    FRANKFURT_HBF, MUNICH_HBF, FakeTransitous, itinerary,
)


# ---------------------------------------------------------------------------
# Realistic fixture data
# ---------------------------------------------------------------------------

MOCK_JOURNEY_RESPONSE = {
    "itineraries": [
        {
            "legs": [
                {
                    "from": {
                        "stopId": "de:06412:10",
                        "name": "Frankfurt(Main)Hbf",
                        "type": "station",
                    },
                    "to": {
                        "stopId": "de:09162:100",
                        "name": "München Hbf",
                        "type": "station",
                    },
                    "startTime": "2026-03-15T15:30:00+01:00",
                    "endTime": "2026-03-15T19:45:00+01:00",
                    "mode": "HIGHSPEED_RAIL",
                    "tripShortName": "ICE 1234",
                }
            ]
        },
        {
            "legs": [
                {
                    "from": {
                        "stopId": "de:06412:10",
                        "name": "Frankfurt(Main)Hbf",
                        "type": "station",
                    },
                    "to": {
                        "stopId": "de:09162:100",
                        "name": "München Hbf",
                        "type": "station",
                    },
                    "startTime": "2026-03-15T17:00:00+01:00",
                    "endTime": "2026-03-15T21:10:00+01:00",
                    "mode": "LONG_DISTANCE",
                    "tripShortName": "IC 5678",
                }
            ]
        },
    ]
}


# ---------------------------------------------------------------------------
# Tests for get_journeys
# ---------------------------------------------------------------------------


class GetJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()

    def _patch_lookup(self, mock_get):
        """Answer both /v1/geocode and /v6/plan from the fake API."""
        mock_get.side_effect = FakeTransitous(MOCK_JOURNEY_RESPONSE["itineraries"])

    def test_get_journeys_with_departure_time(self):
        departure = datetime(2026, 3, 15, 15, 0, tzinfo=timezone.utc)
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            result = self.service.get_journeys(
                "Frankfurt", "München", departure_time=departure
            )

        # Find the /v6/plan call and inspect its params
        journeys_call = next(
            c for c in mock_get.call_args_list if "/v6/plan" in c.args[0]
        )
        self.assertEqual(journeys_call.kwargs["params"]["time"], departure.isoformat())
        self.assertEqual(journeys_call.kwargs["params"]["arriveBy"], "false")
        self.assertIsInstance(result, list)

    def test_get_journeys_with_arrival_time(self):
        arrival = datetime(2026, 3, 15, 19, 45, tzinfo=timezone.utc)
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys(
                "Frankfurt", "München", arrival_time=arrival
            )

        journeys_call = next(
            c for c in mock_get.call_args_list if "/v6/plan" in c.args[0]
        )
        self.assertEqual(journeys_call.kwargs["params"]["time"], arrival.isoformat())
        self.assertEqual(journeys_call.kwargs["params"]["arriveBy"], "true")

    def test_get_journeys_defaults_to_now_when_no_time_given(self):
        fixed_now = datetime(2026, 3, 15, 12, 0, 0)
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            with patch("transport.services.railway.datetime") as mock_dt:
                mock_dt.now.return_value = fixed_now
                self.service.get_journeys("Frankfurt", "München")

        journeys_call = next(
            c for c in mock_get.call_args_list if "/v6/plan" in c.args[0]
        )
        self.assertEqual(journeys_call.kwargs["params"]["arriveBy"], "false")
        self.assertEqual(
            journeys_call.kwargs["params"]["time"],
            "2026-03-15T12:00:00+01:00",
        )

    def test_naive_times_use_berlin_timezone_and_aware_times_are_preserved(self):
        for value, expected in (
            (datetime(2026, 3, 28, 14), "2026-03-28T14:00:00+01:00"),
            (datetime(2026, 7, 28, 14), "2026-07-28T14:00:00+02:00"),
            (datetime(2026, 7, 28, 14, tzinfo=timezone.utc), "2026-07-28T14:00:00+00:00"),
        ):
            with (
                self.subTest(value=value),
                patch("transport.services.railway.requests.get") as mock_get,
            ):
                self._patch_lookup(mock_get)
                self.service.get_journeys("Frankfurt", "München", departure_time=value)
                self.assertEqual(mock_get.call_args.kwargs["params"]["time"], expected)

    def test_times_are_sent_without_microseconds(self):
        # Transitous silently answers for another day when given microseconds.
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys(
                "Frankfurt", "München", departure_time=datetime(2026, 3, 15, 12, 0, 30, 428279)
            )
        self.assertEqual(
            mock_get.call_args.kwargs["params"]["time"], "2026-03-15T12:00:30+01:00"
        )

    def test_get_journeys_uses_station_ids_in_params(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys("Frankfurt", "München")

        journeys_call = next(
            c for c in mock_get.call_args_list if "/v6/plan" in c.args[0]
        )
        params = journeys_call.kwargs["params"]
        self.assertEqual(params["fromPlace"], FRANKFURT_HBF["id"])
        self.assertEqual(params["toPlace"], MUNICH_HBF["id"])

    def test_get_journeys_constructs_correct_url(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys("Frankfurt", "München")

        journeys_call = next(
            c for c in mock_get.call_args_list if "/v6/plan" in c.args[0]
        )
        self.assertEqual(journeys_call.args[0], "https://api.transitous.org/api/v6/plan")
        params = journeys_call.kwargs["params"]
        self.assertEqual(params["transitModes"], "RAIL,TRAM,BUS")
        self.assertNotIn("COACH", params["transitModes"])
        self.assertNotIn("maxTransfers", params)
        self.assertEqual(params["detailedLegs"], "false")
        self.assertIn("User-Agent", journeys_call.kwargs["headers"])

    def test_get_journeys_respects_results_param(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys("Frankfurt", "München", results=3)

        journeys_call = next(
            c for c in mock_get.call_args_list if "/v6/plan" in c.args[0]
        )
        self.assertEqual(journeys_call.kwargs["params"]["numItineraries"], 3)

    def test_missing_stop_returns_no_journeys(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value.json.return_value = []
            self.assertEqual(self.service.get_journeys("Nowhere", "München"), [])
        self.assertTrue(all("/v1/geocode" in c.args[0] for c in mock_get.call_args_list))

    def test_get_journeys_propagates_api_error(self):
        api = FakeTransitous()

        def side_effect(url, params=None, **kwargs):
            response = api(url, params, **kwargs)
            if "/v6/plan" in url:
                response.raise_for_status.side_effect = Exception("503 Service Unavailable")
            return response

        with patch("transport.services.railway.requests.get", side_effect=side_effect):
            with self.assertRaisesMessage(Exception, "503"):
                self.service.get_journeys("Frankfurt", "München")

    def test_get_journeys_propagates_lookup_error(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value.raise_for_status.side_effect = Exception("500 Server Error")
            with self.assertRaisesMessage(Exception, "500"):
                self.service.get_journeys("Frankfurt", "München")

    def test_get_journeys_extracts_journeys_key_from_response(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            result = self.service.get_journeys("Frankfurt", "München")

        self.assertEqual(len(result), 2)
        self.assertEqual(result, MOCK_JOURNEY_RESPONSE["itineraries"])

    def test_get_journeys_rejects_missing_itineraries(self):
        api = FakeTransitous()

        def side_effect(url, params=None, **kwargs):
            response = api(url, params, **kwargs)
            if "/v6/plan" in url:
                response.json.return_value = {}
            return response

        with patch("transport.services.railway.requests.get", side_effect=side_effect):
            with self.assertRaises(MalformedTransitousResponse):
                self.service.get_journeys("Frankfurt", "München")


# ---------------------------------------------------------------------------
# Tests for get_and_save_journeys
# ---------------------------------------------------------------------------


class GetAndSaveJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()

    def test_get_and_save_returns_saved_journeys(self):
        api = FakeTransitous(MOCK_JOURNEY_RESPONSE["itineraries"])
        with patch("transport.services.railway.requests.get", side_effect=api):
            result = self.service.get_and_save_journeys("Frankfurt", "München")

        self.assertEqual({j.pk for j in result}, set(Journey.objects.values_list("pk", flat=True)))
        self.assertEqual(len(result), 2)


# ---------------------------------------------------------------------------
# Tests for get_or_fetch_journeys
# ---------------------------------------------------------------------------


class GetOrFetchJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()
        self.earliest = datetime(2026, 3, 15, 14, 0, tzinfo=timezone.utc)
        self.latest = datetime(2026, 3, 15, 22, 0, tzinfo=timezone.utc)

    def search(self, api, **kwargs):
        window = {"earliest_time": self.earliest, "latest_time": self.latest, **kwargs}
        with patch("transport.services.railway.requests.get", side_effect=api):
            return self.service.get_or_fetch_journeys("Frankfurt", "München", **window)

    def api_with_arrivals(self, *hours):
        return FakeTransitous([
            itinerary("2026-03-15T10:00:00Z", f"2026-03-15T{hour:02}:00:00Z") for hour in hours
        ])

    def test_filters_by_arrival_window_and_orders_latest_first(self):
        api = self.api_with_arrivals(13, 15, 18, 17, 23)
        result = self.search(api, max_results=5)
        self.assertEqual([j.arrival_time.hour for j in result], [18, 17, 15])

    def test_departure_mode_filters_by_departure_time(self):
        api = FakeTransitous([
            itinerary("2026-03-15T12:00:00Z", "2026-03-15T16:00:00Z"),
            itinerary("2026-03-15T16:00:00Z", "2026-03-15T23:00:00Z"),
        ])
        result = self.search(api, mode="departure")
        self.assertEqual([j.departure_time.hour for j in result], [16])
        params = api.params_for("/v6/plan")[0]
        self.assertEqual((params["time"], params["arriveBy"]), (self.earliest.isoformat(), "false"))

    def test_arrival_mode_asks_for_the_latest_arrival(self):
        api = self.api_with_arrivals(17)
        self.search(api, max_results=2)
        params = api.params_for("/v6/plan")[0]
        self.assertEqual((params["time"], params["arriveBy"]), (self.latest.isoformat(), "true"))
        self.assertEqual(params["numItineraries"], 2)

    def test_naive_window_uses_berlin_time(self):
        api = self.api_with_arrivals(13)
        result = self.search(
            api, earliest_time=datetime(2026, 3, 15, 14), latest_time=datetime(2026, 3, 15, 15)
        )
        self.assertEqual(len(result), 1)

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            self.search(FakeTransitous(), mode="departing")
