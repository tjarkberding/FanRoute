from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from transport.models import Journey, Station
from transport.services.railway import MainStation, RailwayService
from transport.tests.fake_transitous import FRANKFURT_HBF, MUNICH_HBF, FakeTransitous


# ---------------------------------------------------------------------------
# Realistic fixture data
# ---------------------------------------------------------------------------

MOCK_JOURNEY_RESPONSE = {
    "itineraries": [
        {
            "legs": [
                {
                    "from": {
                        "stopId": "8000105",
                        "name": "Frankfurt(Main)Hbf",
                        "type": "station",
                    },
                    "to": {
                        "stopId": "8000261",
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
                        "stopId": "8000105",
                        "name": "Frankfurt(Main)Hbf",
                        "type": "station",
                    },
                    "to": {
                        "stopId": "8000261",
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
            result = self.service.get_journeys(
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
            with self.subTest(value=value), patch("transport.services.railway.requests.get") as mock_get:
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

    def test_get_journeys_returns_empty_list_when_key_missing(self):
        api = FakeTransitous()

        def side_effect(url, params=None, **kwargs):
            response = api(url, params, **kwargs)
            if "/v6/plan" in url:
                response.json.return_value = {}
            return response

        with patch("transport.services.railway.requests.get", side_effect=side_effect):
            result = self.service.get_journeys("Frankfurt", "München")

        self.assertEqual(result, [])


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


def _make_db_journey(origin_ibnr, dest_ibnr, arrival: datetime) -> Journey:
    origin, _ = Station.objects.get_or_create(
        stop_id=origin_ibnr, defaults={"name": f"Station {origin_ibnr}"}
    )
    destination, _ = Station.objects.get_or_create(
        stop_id=dest_ibnr, defaults={"name": f"Station {dest_ibnr}"}
    )
    return Journey.objects.create(
        origin=origin,
        destination=destination,
        departure_time=datetime(2026, 3, 15, 10, 0, tzinfo=timezone.utc),
        arrival_time=arrival,
        search_origin_id=origin_ibnr,
        search_destination_id=dest_ibnr,
    )


class GetOrFetchJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()
        self.earliest = datetime(2026, 3, 15, 14, 0, tzinfo=timezone.utc)
        self.latest = datetime(2026, 3, 15, 22, 0, tzinfo=timezone.utc)
        patcher = patch.object(
            self.service, "find_main_station",
            side_effect=lambda name: MainStation(
                "8000261" if name in ("München", "Station 8000261") else "8000105", name
            ),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_cache_uses_station_ids_even_when_names_differ_or_collide(self):
        journey = _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 17, tzinfo=timezone.utc)
        )
        journey.origin.name = "S+U Berlin Hauptbahnhof"
        journey.origin.save()
        other = _make_db_journey(
            "other", "8000261", datetime(2026, 3, 15, 18, tzinfo=timezone.utc)
        )
        other.origin.name = "Berlin"
        other.origin.save()
        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Berlin", "München", self.earliest, self.latest
            )
        self.assertEqual([item.pk for item in result], [journey.pk])

    def test_naive_cache_window_uses_berlin_time(self):
        journey = _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 13, tzinfo=timezone.utc)
        )
        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Berlin", "München", datetime(2026, 3, 15, 14),
                datetime(2026, 3, 15, 15), max_results=1,
            )
        self.assertEqual([item.pk for item in result], [journey.pk])

    def test_newly_saved_journey_is_returned_by_stop_id(self):
        itinerary = {
            "legs": [{
                "mode": "HIGHSPEED_RAIL",
                "from": {"stopId": "8000105", "name": "S+U Berlin Hauptbahnhof"},
                "to": {"stopId": "8000261", "name": "München Hbf"},
                "startTime": "2026-03-15T16:00:00Z",
                "endTime": "2026-03-15T19:00:00Z",
                "tripShortName": "ICE 1107",
            }]
        }
        with patch.object(self.service, "_plan_journeys", return_value=[itinerary]) as plan:
            result = self.service.get_or_fetch_journeys(
                "Berlin", "München", self.earliest, self.latest, force_refresh=True
            )
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].origin.name, "S+U Berlin Hauptbahnhof")
        self.assertEqual(plan.call_args.kwargs["start"], "8000105")
        self.assertEqual(plan.call_args.kwargs["destination"], "8000261")

    def test_uses_existing_journeys_when_cache_is_sufficient(self):
        # Create 5 matching journeys in the DB
        for hour in range(15, 20):
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(self.service, "_plan_journeys") as mock_save:
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=3,
            )

        mock_save.assert_not_called()
        self.assertEqual(len(result), 3)

    def test_calls_api_when_db_is_empty(self):
        with patch.object(
            self.service, "_plan_journeys", return_value=[]
        ) as mock_save:
            self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=3,
            )

        mock_save.assert_called_once()
        self.assertEqual(mock_save.call_args.kwargs["results"], 3)

    def test_filters_journeys_outside_time_window(self):
        # Outside window
        _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc)
        )
        # Inside window
        _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 17, 0, tzinfo=timezone.utc)
        )

        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=5,
            )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].arrival_time.hour, 17)

    def test_filters_by_origin_and_destination(self):
        # Matching route
        _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 17, 0, tzinfo=timezone.utc)
        )
        # Different route
        _make_db_journey(
            "9999999", "8888888", datetime(2026, 3, 15, 17, 0, tzinfo=timezone.utc)
        )

        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=5,
            )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].origin.stop_id, "8000105")

    def test_orders_results_by_arrival_time_descending(self):
        for hour in [15, 18, 17, 16]:
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=4,
            )

        arrival_hours = [j.arrival_time.hour for j in result]
        self.assertEqual(arrival_hours, sorted(arrival_hours, reverse=True))

    def test_mode_departure_filters_by_departure_time(self):
        """When mode='departure', journeys are filtered by departure_time within the window"""
        # Create journeys with different departure times
        for hour in [15, 16, 17, 18]:
            journey = _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour + 3, 0, tzinfo=timezone.utc),  # arrival
            )
            # Update departure time
            journey.departure_time = datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc)
            journey.save()

        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,  # 14:00
                self.latest,  # 22:00
                mode="departure",
                max_results=5,
            )

        # Should return journeys with departure between 14:00 and 22:00
        self.assertEqual(len(result), 4)
        departure_hours = [j.departure_time.hour for j in result]
        self.assertTrue(all(14 <= h <= 22 for h in departure_hours))

    def test_mode_arrival_filters_by_arrival_time(self):
        """When mode='arrival' (default), journeys are filtered by arrival_time"""
        # Create journeys with arrivals outside and inside the window
        _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 13, 0, tzinfo=timezone.utc)
        )  # Outside (before)
        _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 17, 0, tzinfo=timezone.utc)
        )  # Inside
        _make_db_journey(
            "8000105", "8000261", datetime(2026, 3, 15, 23, 0, tzinfo=timezone.utc)
        )  # Outside (after)

        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,  # 14:00
                self.latest,  # 22:00
                mode="arrival",
                max_results=5,
            )

        # Should only return journey with arrival between 14:00 and 22:00
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].arrival_time.hour, 17)

    def test_force_refresh_skips_db_cache(self):
        """When force_refresh=True, API is called even if DB has enough journeys"""
        # Pre-populate DB with 5 journeys (more than max_results=3)
        for hour in range(15, 20):
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(
            self.service, "_plan_journeys", return_value=[]
        ) as mock_save:
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=3,
                force_refresh=True,
            )

        # API should be called despite DB having enough journeys
        mock_save.assert_called_once()
        self.assertEqual(mock_save.call_args.kwargs["results"], 3)

    def test_force_refresh_false_uses_cache(self):
        """When force_refresh=False (default), uses DB journeys if sufficient"""
        # Pre-populate DB with enough journeys
        for hour in range(15, 20):
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(
            self.service, "_plan_journeys", return_value=[]
        ) as mock_save:
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=3,
                force_refresh=False,
            )

        # API should NOT be called since DB has enough journeys
        mock_save.assert_not_called()
        self.assertEqual(len(result), 3)

    def test_mode_departure_passes_departure_time_to_api(self):
        """Verify API call uses departure_time param when mode='departure'"""
        with patch.object(
            self.service, "_plan_journeys", return_value=[]
        ) as mock_save:
            self.service.get_or_fetch_journeys(
                "Frankfurt",
                "München",
                self.earliest,
                self.latest,
                mode="departure",
                max_results=3,
            )

        # Verify the API call was made with departure_time
        mock_save.assert_called_once()
        call_kwargs = mock_save.call_args.kwargs
        self.assertIn("departure_time", call_kwargs)
        self.assertEqual(call_kwargs["departure_time"], self.earliest)
        self.assertNotIn("arrival_time", call_kwargs)

    def test_mode_departure_filters_by_departure_time(self):
        """When mode='departure', journeys are filtered by departure_time within the window"""
        # Create journeys with departure times in and out of window
        origin, _ = Station.objects.get_or_create(
            stop_id="8000105", defaults={"name": "Station 8000105"}
        )
        destination, _ = Station.objects.get_or_create(
            stop_id="8000261", defaults={"name": "Station 8000261"}
        )

        # Inside window: departure at 16:00
        journey_in = Journey.objects.create(
            origin=origin,
            destination=destination,
            search_origin_id="8000105",
            search_destination_id="8000261",
            departure_time=datetime(2026, 3, 15, 16, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 20, 0, tzinfo=timezone.utc),
        )

        # Outside window: departure at 12:00 (too early)
        Journey.objects.create(
            origin=origin,
            destination=destination,
            search_origin_id="8000105",
            search_destination_id="8000261",
            departure_time=datetime(2026, 3, 15, 12, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 16, 0, tzinfo=timezone.utc),
        )

        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                mode="departure",
                max_results=5,
            )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].id, journey_in.id)

    def test_mode_arrival_filters_by_arrival_time(self):
        """When mode='arrival' (default), journeys are filtered by arrival_time"""
        origin, _ = Station.objects.get_or_create(
            stop_id="8000105", defaults={"name": "Station 8000105"}
        )
        destination, _ = Station.objects.get_or_create(
            stop_id="8000261", defaults={"name": "Station 8000261"}
        )

        # Inside window: arrival at 17:00
        journey_in = Journey.objects.create(
            origin=origin,
            destination=destination,
            search_origin_id="8000105",
            search_destination_id="8000261",
            departure_time=datetime(2026, 3, 15, 13, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 17, 0, tzinfo=timezone.utc),
        )

        # Outside window: arrival at 23:00 (too late)
        Journey.objects.create(
            origin=origin,
            destination=destination,
            search_origin_id="8000105",
            search_destination_id="8000261",
            departure_time=datetime(2026, 3, 15, 19, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 23, 0, tzinfo=timezone.utc),
        )

        with patch.object(self.service, "_plan_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                mode="arrival",
                max_results=5,
            )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].id, journey_in.id)

    def test_force_refresh_skips_db_cache(self):
        """When force_refresh=True, API is called even if DB has enough journeys"""
        # Pre-populate 5 matching journeys
        for hour in range(15, 20):
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(
            self.service, "_plan_journeys", return_value=[]
        ) as mock_save:
            self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=3,
                force_refresh=True,
            )

        # API should be called even though DB has 5 journeys
        mock_save.assert_called_once()
        self.assertEqual(mock_save.call_args.kwargs["results"], 3)

    def test_force_refresh_false_uses_cache(self):
        """When force_refresh=False (default), uses DB journeys if sufficient"""
        # Pre-populate 5 matching journeys
        for hour in range(15, 20):
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(
            self.service, "_plan_journeys", return_value=[]
        ) as mock_save:
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=3,
                force_refresh=False,
            )

        # API should NOT be called since DB has enough
        mock_save.assert_not_called()
        self.assertEqual(len(result), 3)

    def test_mode_departure_passes_departure_time_to_api(self):
        """Verify API call uses departure_time param when mode='departure'"""
        with patch.object(
            self.service, "_plan_journeys", return_value=[]
        ) as mock_save:
            self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                mode="departure",
                max_results=3,
            )

        mock_save.assert_called_once()
        call_kwargs = mock_save.call_args.kwargs
        self.assertIn("departure_time", call_kwargs)
        self.assertEqual(call_kwargs["departure_time"], self.earliest)
        self.assertNotIn("arrival_time", call_kwargs)
