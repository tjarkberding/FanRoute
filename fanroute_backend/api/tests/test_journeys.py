from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from transport.models import Station, Journey


class JourneySearchViewTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = "/api/journeys/search/"

    def test_search_maps_and_returns_journey_with_naive_datetime(self):
        def response(url, params, **kwargs):
            mock = MagicMock()
            if url.endswith("/v1/geocode"):
                name = params["text"]
                berlin = name == "Berlin Hauptbahnhof"
                mock.json.return_value = [{
                    "type": "STOP",
                    "id": "berlin" if berlin else "munich",
                    "name": "S+U Berlin Hauptbahnhof" if berlin else "München Hbf",
                    "lat": 52.52 if berlin else 48.14,
                    "lon": 13.37 if berlin else 11.56,
                }]
            else:
                self.assertEqual(params["time"], "2026-03-28T14:00:00+01:00")
                mock.json.return_value = {"itineraries": [{"legs": [{
                    "mode": "HIGHSPEED_RAIL",
                    "from": {"stopId": "berlin", "name": "S+U Berlin Hauptbahnhof"},
                    "to": {"stopId": "munich", "name": "München Hbf"},
                    "startTime": "2026-03-28T09:00:00+01:00",
                    "endTime": "2026-03-28T13:30:00+01:00",
                    "tripShortName": "ICE 1107",
                }]}]}
            return mock

        with patch("transport.services.railway.requests.get", side_effect=response) as mock_get:
            result = self.client.get(self.url, {
                "origin": "Berlin", "destination": "München",
                "datetime": "2026-03-28T14:00:00",
            })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.data["journeys"]), 1)
        self.assertEqual(result.data["journeys"][0]["origin"]["name"], "S+U Berlin Hauptbahnhof")
        self.assertEqual(result.data["journeys"][0]["origin"]["ibnr"], "berlin")
        self.assertEqual(mock_get.call_count, 3)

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
        destination = Station.objects.create(name="München Hbf", stop_id="8000261")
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
