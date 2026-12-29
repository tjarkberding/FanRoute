from datetime import datetime, timezone
from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from transport.models import Station, Journey, JourneySearch
from transport.tests.fake_transitous import FakeTransitous, itinerary


class JourneySearchViewTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.url = "/api/journeys/search/"

    def test_unknown_origin_returns_its_field_and_entered_text(self):
        query = {"origin": "Nowhere", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00Z"}

        with patch("transport.services.railway.requests.get", side_effect=FakeTransitous()):
            response = self.client.get(self.url, query)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {
            "code": "unknown_places",
            "fields": {"origin": "Nowhere"},
        })

    def test_unknown_destination_or_both_places_are_reported(self):
        for origin, destination, fields in (
            ("Frankfurt", "Nowhere", {"destination": "Nowhere"}),
            (" Missing origin ", "Missing destination", {
                "origin": " Missing origin ", "destination": "Missing destination",
            }),
        ):
            with self.subTest(fields=fields):
                query = {"origin": origin, "destination": destination,
                         "datetime": "2026-03-28T14:00:00Z"}
                with patch("transport.services.railway.requests.get", side_effect=FakeTransitous()):
                    response = self.client.get(self.url, query)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data, {"code": "unknown_places", "fields": fields})

    def test_transitous_failures_return_502_at_lookup_and_planning(self):
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00Z"}
        for path in ("/v1/geocode", "/v6/plan"):
            for failure in ("http", "timeout", "connection"):
                with self.subTest(path=path, failure=failure):
                    cache.clear()
                    api = FakeTransitous()

                    def failing_api(url, path=path, failure=failure, api=api, **kwargs):
                        if url.endswith(path):
                            if failure == "timeout":
                                raise requests.Timeout()
                            if failure == "connection":
                                raise requests.ConnectionError()
                            response = api(url, **kwargs)
                            response.raise_for_status.side_effect = requests.HTTPError()
                            return response
                        return api(url, **kwargs)

                    with patch("transport.services.railway.requests.get", side_effect=failing_api):
                        response = self.client.get(self.url, query)
                    self.assertEqual(response.status_code, 502)
                    self.assertEqual(response.data, {"code": "timetable_unavailable"})

    def test_transitous_requests_have_a_timeout(self):
        api = FakeTransitous()
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00Z"}
        paths = []

        def timed_api(url, **kwargs):
            self.assertGreater(kwargs["timeout"], 0)
            paths.append(url.rsplit("/", 1)[-1])
            return api(url, **kwargs)

        with patch("transport.services.railway.requests.get", side_effect=timed_api):
            response = self.client.get(self.url, query)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["journeys"], [])
        self.assertIn("geocode", paths)
        self.assertIn("plan", paths)

    def test_malformed_transitous_response_returns_502(self):
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00Z"}
        api = FakeTransitous()

        def malformed(url, **kwargs):
            response = api(url, **kwargs)
            if url.endswith("/v6/plan"):
                response.json.return_value = {}
            return response

        with patch("requests.get", side_effect=malformed):
            response = self.client.get(self.url, query)
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.data, {"code": "timetable_unavailable"})

    def test_departure_search_excludes_journeys_before_requested_time(self):
        api = FakeTransitous([
            itinerary("2026-03-28T13:59:00+01:00", "2026-03-28T15:00:00+01:00"),
            itinerary("2026-03-28T14:00:00+01:00", "2026-03-28T15:01:00+01:00"),
        ])
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00", "mode": "departure"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            result = self.client.get(self.url, query)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.data["journeys"]), 1)
        self.assertEqual(result.data["journeys"][0]["departure_time"], "2026-03-28T13:00:00Z")

    def test_departure_search_keeps_five_earliest_in_default_window(self):
        api = FakeTransitous([
            itinerary(f"2026-03-28T{hour:02}:00:00Z", f"2026-03-28T{hour + 1:02}:00:00Z")
            for hour in (17, 15, 13, 16, 14, 12, 18)
        ])
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T13:00:00Z", "mode": "departure"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            result = self.client.get(self.url, query)
            repeated = self.client.get(self.url, query)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(
            [j["departure_time"] for j in result.data["journeys"]],
            [f"2026-03-28T{hour:02}:00:00Z" for hour in (13, 14, 15, 16, 17)],
        )
        self.assertEqual(repeated.data, result.data)
        self.assertEqual(len(api.params_for("/v6/plan")), 1)

    def test_search_fetches_extra_itineraries_to_fill_five_results(self):
        first = itinerary("2026-03-28T13:00:00Z", "2026-03-28T14:00:00Z")
        api = FakeTransitous([
            first, first,
            itinerary("2026-03-28T12:00:00Z", "2026-03-28T13:00:00Z"),
            *[
                itinerary(f"2026-03-28T{hour:02}:00:00Z", f"2026-03-28T{hour + 1:02}:00:00Z")
                for hour in (14, 15, 16, 17)
            ],
        ])
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T13:00:00Z", "mode": "departure"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            result = self.client.get(self.url, query)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(
            [j["departure_time"] for j in result.data["journeys"]],
            [f"2026-03-28T{hour:02}:00:00Z" for hour in (13, 14, 15, 16, 17)],
        )
        self.assertEqual([p["numItineraries"] for p in api.params_for("/v6/plan")], [10])

    def test_arrival_search_keeps_five_latest_in_default_window(self):
        api = FakeTransitous([
            itinerary(f"2026-03-28T{hour - 1:02}:00:00Z", f"2026-03-28T{hour:02}:00:00Z")
            for hour in (13, 11, 17, 12, 14, 16, 15, 18)
        ])
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T17:00:00Z", "mode": "arrival"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            result = self.client.get(self.url, query)
            repeated = self.client.get(self.url, query)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(
            [j["arrival_time"] for j in result.data["journeys"]],
            [f"2026-03-28T{hour:02}:00:00Z" for hour in (17, 16, 15, 14, 13)],
        )
        self.assertEqual(repeated.data, result.data)
        self.assertEqual(len(api.params_for("/v6/plan")), 1)

    def test_custom_window_includes_both_boundaries_in_each_mode(self):
        for mode, times in (("departure", (12, 13, 15, 16)), ("arrival", (10, 11, 13, 14))):
            with self.subTest(mode=mode):
                api = FakeTransitous([
                    itinerary(
                        f"2026-03-28T{hour:02}:00:00Z",
                        f"2026-03-28T{hour:02}:00:00Z",
                    ) for hour in times
                ])
                query = {"origin": "Frankfurt", "destination": "Munich",
                         "datetime": "2026-03-28T13:00:00Z",
                         "mode": mode, "window_hours": "2"}
                with patch("transport.services.railway.requests.get", side_effect=api):
                    result = self.client.get(self.url, query)
                self.assertEqual(result.status_code, 200)
                self.assertEqual(
                    [j[f"{mode}_time"] for j in result.data["journeys"]],
                    [f"2026-03-28T{hour:02}:00:00Z" for hour in
                     ((13, 15) if mode == "departure" else (13, 11))],
                )

    def test_arrival_window_spans_spring_clock_change(self):
        api = FakeTransitous([
            itinerary("2026-03-28T23:00:00+01:00", "2026-03-29T00:45:00+01:00"),
            itinerary("2026-03-28T23:00:00+01:00", "2026-03-29T00:15:00+01:00"),
        ])
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-29T05:30:00", "mode": "arrival"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            for value in ("2026-03-29T05:30:00", "2026-03-29T05:30:00+02:00"):
                with self.subTest(value=value):
                    result = self.client.get(self.url, {**query, "datetime": value})
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(
                        [j["arrival_time"] for j in result.data["journeys"]],
                        ["2026-03-28T23:45:00Z"],
                    )

    def test_departure_window_spans_autumn_clock_change(self):
        api = FakeTransitous([
            itinerary("2026-10-25T04:45:00+01:00", "2026-10-25T06:00:00+01:00"),
            itinerary("2026-10-25T04:15:00+01:00", "2026-10-25T06:00:00+01:00"),
        ])
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-10-25T01:30:00", "mode": "departure"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            result = self.client.get(self.url, query)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(
            [j["departure_time"] for j in result.data["journeys"]],
            ["2026-10-25T03:15:00Z"],
        )

    def test_invalid_window_returns_400(self):
        with patch("transport.services.railway.requests.get", side_effect=FakeTransitous()):
            for window in ("not-a-number", "0", "-1", "999999999999999999999999999999"):
                with self.subTest(window=window):
                    response = self.client.get(self.url, {
                        "origin": "Frankfurt", "destination": "Munich",
                        "datetime": "2026-03-28T13:00:00Z", "window_hours": window,
                    })
                    self.assertEqual(response.status_code, 400)

    def test_repeated_empty_search_is_cached_and_refresh_can_replace_it(self):
        api = FakeTransitous()
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00Z", "mode": "departure"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            first = self.client.get(self.url, query)
            api.itineraries = [
                itinerary("2026-03-28T14:00:00Z", "2026-03-28T15:00:00Z")
            ]
            repeated = self.client.get(self.url, query)
            refreshed = self.client.get(self.url, {**query, "refresh": "true"})
            after_refresh = self.client.get(self.url, query)

        self.assertEqual(first.data["journeys"], [])
        self.assertEqual(repeated.data, first.data)
        self.assertEqual(len(refreshed.data["journeys"]), 1)
        self.assertEqual(after_refresh.data, refreshed.data)
        self.assertEqual(len(api.params_for("/v6/plan")), 2)

    def test_incomplete_cached_answer_is_fetched_again(self):
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00Z", "mode": "departure"}
        for missing in ("some", "all", "legacy"):
            with self.subTest(missing=missing):
                JourneySearch.objects.all().delete()
                Journey.objects.all().delete()
                api = FakeTransitous([
                    itinerary("2026-03-28T14:00:00Z", "2026-03-28T15:00:00Z"),
                    itinerary("2026-03-28T15:00:00Z", "2026-03-28T16:00:00Z"),
                ])
                with patch("transport.services.railway.requests.get", side_effect=api):
                    first = self.client.get(self.url, query)
                    ids = [journey["id"] for journey in first.data["journeys"]]
                    self.assertEqual(len(ids), 2)
                    if missing == "legacy":
                        JourneySearch.objects.update(journey_count=None)
                    else:
                        deleted_ids = ids[:1] if missing == "some" else ids
                        Journey.objects.filter(pk__in=deleted_ids).delete()
                    repeated = self.client.get(self.url, query)

                self.assertEqual(len(repeated.data["journeys"]), 2)
                self.assertEqual(len(api.params_for("/v6/plan")), 2)

    def test_search_maps_and_returns_journey_with_naive_datetime(self):
        api = FakeTransitous([itinerary(
            "2026-03-28T09:00:00+01:00", "2026-03-28T13:30:00+01:00"
        )])
        query = {"origin": "Frankfurt", "destination": "Munich",
                 "datetime": "2026-03-28T14:00:00"}

        with patch("transport.services.railway.requests.get", side_effect=api):
            result = self.client.get(self.url, query)
            request_count = len(api.requests)
            repeated = self.client.get(self.url, query)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.data["journeys"]), 1)
        journey = result.data["journeys"][0]
        self.assertEqual(journey["origin"]["name"], "Frankfurt (Main) Hauptbahnhof")
        self.assertEqual(journey["origin"]["ibnr"], "de:06412:10")
        self.assertEqual(repeated.data, result.data)
        self.assertEqual(len(api.requests), request_count)
        self.assertEqual(
            [p["time"] for p in api.params_for("/v6/plan")], ["2026-03-28T13:00:00+00:00"]
        )

    def test_search_requires_origin_destination_datetime(self):
        """400 error when required params are missing"""
        # Missing all params
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

        # Missing destination
        response = self.client.get(
            self.url, {"origin": "Berlin", "datetime": "2026-03-28T14:00:00"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Missing datetime
        response = self.client.get(
            self.url, {"origin": "Berlin", "destination": "Munich"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_search_invalid_datetime_format(self):
        """400 error for malformed datetime"""
        response = self.client.get(
            self.url,
            {
                "origin": "Berlin",
                "destination": "Munich",
                "datetime": "not-a-date",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertIn("datetime", response.data["error"].lower())

    def test_search_invalid_mode(self):
        """400 error when mode is not arrival/departure"""
        response = self.client.get(
            self.url,
            {
                "origin": "Berlin",
                "destination": "Munich",
                "datetime": "2026-03-28T14:00:00",
                "mode": "invalid",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("mode", response.data["error"].lower())

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_search_valid_params_returns_journeys(self, mock_get_journeys):
        """Successful search returns journey list"""
        # Create mock journey data
        origin = Station.objects.create(name="Berlin Hbf", stop_id="8000001")
        destination = Station.objects.create(name="München Hbf", stop_id="de:09162:100")
        journey = Journey.objects.create(
            origin=origin,
            destination=destination,
            departure_time=datetime(2026, 3, 28, 14, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 28, 18, 0, tzinfo=timezone.utc),
        )
        mock_get_journeys.return_value = [journey]

        response = self.client.get(
            self.url,
            {
                "origin": "Berlin",
                "destination": "Munich",
                "datetime": "2026-03-28T14:00:00",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("journeys", response.data)
        self.assertEqual(len(response.data["journeys"]), 1)
        self.assertEqual(response.data["journeys"][0]["id"], journey.id)

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_search_mode_arrival(self, mock_get_journeys):
        """mode=arrival is accepted and passed to service"""
        mock_get_journeys.return_value = []

        response = self.client.get(
            self.url,
            {
                "origin": "Berlin",
                "destination": "Munich",
                "datetime": "2026-03-28T14:00:00",
                "mode": "arrival",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_get_journeys.assert_called_once()
        call_kwargs = mock_get_journeys.call_args.kwargs
        self.assertEqual(call_kwargs["mode"], "arrival")

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_search_mode_departure(self, mock_get_journeys):
        """mode=departure is accepted and passed to service"""
        mock_get_journeys.return_value = []

        response = self.client.get(
            self.url,
            {
                "origin": "Berlin",
                "destination": "Munich",
                "datetime": "2026-03-28T14:00:00",
                "mode": "departure",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_get_journeys.assert_called_once()
        call_kwargs = mock_get_journeys.call_args.kwargs
        self.assertEqual(call_kwargs["mode"], "departure")

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_search_refresh_true_forces_api_call(self, mock_get_journeys):
        """refresh=true triggers force_refresh parameter"""
        mock_get_journeys.return_value = []

        response = self.client.get(
            self.url,
            {
                "origin": "Berlin",
                "destination": "Munich",
                "datetime": "2026-03-28T14:00:00",
                "refresh": "true",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_get_journeys.assert_called_once()
        call_kwargs = mock_get_journeys.call_args.kwargs
        self.assertTrue(call_kwargs["force_refresh"])

    @patch("transport.services.railway.RailwayService.get_or_fetch_journeys")
    def test_search_window_hours_param(self, mock_get_journeys):
        """Custom window_hours value is respected"""
        mock_get_journeys.return_value = []

        response = self.client.get(
            self.url,
            {
                "origin": "Berlin",
                "destination": "Munich",
                "datetime": "2026-03-28T14:00:00",
                "window_hours": "5",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_get_journeys.assert_called_once()

        # Verify that earliest_time and latest_time span 5 hours
        call_kwargs = mock_get_journeys.call_args.kwargs
        earliest = call_kwargs["earliest_time"]
        latest = call_kwargs["latest_time"]
        time_diff = (latest - earliest).total_seconds() / 3600
        self.assertEqual(time_diff, 5.0)
