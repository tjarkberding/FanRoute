from datetime import datetime, timezone
from unittest.mock import patch, MagicMock, call

from django.test import TestCase

from transport.models import Journey, Station
from transport.services.railway import RailwayService


# ---------------------------------------------------------------------------
# Realistic fixture data
# ---------------------------------------------------------------------------

MOCK_LOCATIONS_RESPONSE = [
    {"type": "STOP", "id": "platform", "parentId": "8000105", "name": "Frankfurt(Main)Hbf",
     "lat": 50.1, "lon": 8.66},
    {"type": "STOP", "id": "8000261", "name": "München Hbf", "lat": 48.14, "lon": 11.56},
    {"type": "PLACE", "id": "990001", "name": "Some Museum"},
    {"type": "ADDRESS", "id": "990002", "name": "Some Street 1"},
]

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


MOCK_LOCATIONS_FRANKFURT = [
    {"type": "STOP", "id": "platform", "parentId": "8000105", "name": "Frankfurt(Main)Hbf",
     "lat": 50.1, "lon": 8.66},
]

MOCK_LOCATIONS_MUNICH = [
    {"type": "STOP", "id": "8000261", "name": "München Hbf", "lat": 48.14, "lon": 11.56},
]


def _mock_journeys(**_kwargs):
    mock = MagicMock()
    mock.raise_for_status = lambda: None
    mock.json.return_value = MOCK_JOURNEY_RESPONSE
    return mock


# ---------------------------------------------------------------------------
# Tests for __lookup_station_ids  (accessed via name-mangling)
# ---------------------------------------------------------------------------


class LookupStationIdsTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()
        # Access the name-mangled private method
        self._lookup = self.service._RailwayService__lookup_station_ids

    def test_lookup_returns_name_and_id(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                raise_for_status=lambda: None,
                json=lambda: MOCK_LOCATIONS_RESPONSE,
            )
            results = self._lookup("Anywhere", limit=5)

        self.assertIsInstance(results, list)
        self.assertTrue(all("name" in r and "id" in r for r in results))

    def test_lookup_filters_out_poi_and_address(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                raise_for_status=lambda: None,
                json=lambda: MOCK_LOCATIONS_RESPONSE,
            )
            results = self._lookup("Anywhere", limit=5)

        returned_ids = {r["id"] for r in results}
        self.assertNotIn("990001", returned_ids)  # poi
        self.assertNotIn("990002", returned_ids)  # address
        self.assertEqual(len(results), 2)  # only the two stop/station entries
        self.assertIn("8000105", returned_ids)
        self.assertNotIn("platform", returned_ids)

    def test_lookup_respects_limit_param(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                raise_for_status=lambda: None,
                json=lambda: MOCK_LOCATIONS_RESPONSE,
            )
            results = self._lookup("Anywhere", limit=1)

            _, kwargs = mock_get.call_args
            self.assertEqual(kwargs["params"], {"text": "Anywhere", "type": "STOP"})
            self.assertEqual(len(results), 1)
            self.assertEqual(mock_get.call_args.args[0], "https://api.transitous.org/api/v1/geocode")
            self.assertIn("User-Agent", kwargs["headers"])

    def test_lookup_handles_empty_response(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                raise_for_status=lambda: None,
                json=lambda: [],
            )
            results = self._lookup("Nowhere", limit=5)

        self.assertEqual(results, [])

    def test_lookup_propagates_api_error(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value.raise_for_status.side_effect = Exception(
                "500 Server Error"
            )

            with self.assertRaises(Exception):
                self._lookup("Frankfurt", limit=1)

    def test_city_names_select_german_hauptbahnhof(self):
        examples = (
            ("Berlin", "Berlin Hauptbahnhof", "S+U Berlin Hauptbahnhof", 52.52, 13.37),
            ("München", "München Hbf", "München Hbf", 48.14, 11.56),
            ("Frankfurt", "Frankfurt(Main)Hbf", "Frankfurt(Main)Hbf", 50.1, 8.66),
            ("Dortmund", "Dortmund Hbf", "Dortmund Hbf", 51.52, 7.46),
        )
        for city, query, station, lat, lon in examples:
            with self.subTest(city=city), patch("transport.services.railway.requests.get") as mock_get:
                mock_get.return_value.json.return_value = [
                    {"type": "STOP", "id": "wrong", "name": f"{city} Ost"},
                    {"type": "STOP", "id": "wrong-country", "name": station, "lat": 4, "lon": -74},
                    {"type": "STOP", "id": "platform", "parentId": "hbf", "name": station,
                     "lat": lat, "lon": lon},
                ]
                result = self._lookup(city, limit=1)
                self.assertEqual(result, [{"id": "hbf", "name": station}])
                self.assertEqual(mock_get.call_args.kwargs["params"]["text"], query)

    def test_city_without_hauptbahnhof_match_returns_no_stop(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value.json.return_value = [
                {"type": "STOP", "id": "wrong", "name": "München Ost"}
            ]
            self.assertEqual(self._lookup("München"), [])


# ---------------------------------------------------------------------------
# Tests for get_journeys
# ---------------------------------------------------------------------------


class GetJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()

    def _patch_lookup(self, mock_get):
        """Configure mock_get to handle both /v1/geocode and /v6/plan calls.

        The first /v1/geocode call (origin) returns Frankfurt, the second
        (destination) returns Munich, so params["from"] and params["to"] are
        distinct and realistic.
        """
        location_call_count = [0]

        def side_effect(url, params=None, **kwargs):
            m = MagicMock()
            m.raise_for_status = lambda: None
            if "/v1/geocode" in url:
                location_call_count[0] += 1
                if location_call_count[0] == 1:
                    m.json.return_value = MOCK_LOCATIONS_FRANKFURT
                else:
                    m.json.return_value = MOCK_LOCATIONS_MUNICH
            else:
                m.json.return_value = MOCK_JOURNEY_RESPONSE
            return m

        mock_get.side_effect = side_effect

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

    def test_get_journeys_uses_station_ids_in_params(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys("Frankfurt", "München")

        journeys_call = next(
            c for c in mock_get.call_args_list if "/v6/plan" in c.args[0]
        )
        params = journeys_call.kwargs["params"]
        self.assertEqual(params["fromPlace"], "8000105")
        self.assertEqual(params["toPlace"], "8000261")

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
        def side_effect(url, params=None, **kwargs):
            m = MagicMock()
            if "/v1/geocode" in url:
                m.raise_for_status = lambda: None
                m.json.return_value = MOCK_LOCATIONS_RESPONSE
            else:
                m.raise_for_status.side_effect = Exception("503 Service Unavailable")
            return m

        with patch("transport.services.railway.requests.get", side_effect=side_effect):
            with self.assertRaises(Exception):
                self.service.get_journeys("Frankfurt", "München")

    def test_get_journeys_extracts_journeys_key_from_response(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            result = self.service.get_journeys("Frankfurt", "München")

        self.assertEqual(len(result), 2)
        self.assertEqual(result, MOCK_JOURNEY_RESPONSE["itineraries"])

    def test_get_journeys_returns_empty_list_when_key_missing(self):
        def side_effect(url, params=None, **kwargs):
            m = MagicMock()
            m.raise_for_status = lambda: None
            if "/v1/geocode" in url:
                m.json.return_value = MOCK_LOCATIONS_RESPONSE
            else:
                m.json.return_value = {}  # no "journeys" key
            return m

        with patch("transport.services.railway.requests.get", side_effect=side_effect):
            result = self.service.get_journeys("Frankfurt", "München")

        self.assertEqual(result, [])


# ---------------------------------------------------------------------------
# Tests for get_and_save_journeys
# ---------------------------------------------------------------------------


class GetAndSaveJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()

    def test_get_and_save_delegates_to_get_journeys_and_mapper(self):
        mock_api_data = MOCK_JOURNEY_RESPONSE["itineraries"]

        with (
            patch.object(
                self.service, "get_journeys", return_value=mock_api_data
            ) as mock_gj,
            patch.object(
                self.service.mapper, "create_journeys", return_value=[]
            ) as mock_cj,
        ):
            self.service.get_and_save_journeys("Frankfurt", "München")

        mock_gj.assert_called_once_with("Frankfurt", "München", None, None, 5)
        mock_cj.assert_called_once_with(mock_api_data)

    def test_get_and_save_returns_journey_objects(self):
        origin = Station.objects.create(stop_id="8000105", name="Frankfurt(Main)Hbf")
        destination = Station.objects.create(stop_id="8000261", name="München Hbf")
        fake_journey = Journey.objects.create(
            origin=origin,
            destination=destination,
            departure_time=datetime(2026, 3, 15, 15, 30, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 19, 45, tzinfo=timezone.utc),
        )

        with (
            patch.object(self.service, "get_journeys", return_value=[]),
            patch.object(
                self.service.mapper, "create_journeys", return_value=[fake_journey]
            ),
        ):
            result = self.service.get_and_save_journeys("Frankfurt", "München")

        self.assertIsInstance(result, list)
        self.assertIsInstance(result[0], Journey)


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
    )


class GetOrFetchJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()
        self.earliest = datetime(2026, 3, 15, 14, 0, tzinfo=timezone.utc)
        self.latest = datetime(2026, 3, 15, 22, 0, tzinfo=timezone.utc)
        patcher = patch.object(
            self.service, "_RailwayService__lookup_station_ids",
            side_effect=lambda name, limit: [{"id": "8000261" if name in (
                "München", "Station 8000261"
            ) else "8000105"}],
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_cache_uses_stop_ids_even_when_names_differ_or_collide(self):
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

    def test_calls_api_for_only_the_missing_count(self):
        # Pre-populate 1 matching journey; need 3 → should fetch 2
        _make_db_journey(
            "8000105",
            "8000261",
            datetime(2026, 3, 15, 16, 0, tzinfo=timezone.utc),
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
            )

        mock_save.assert_called_once()
        # get_or_fetch_journeys calls get_and_save_journeys with keyword args
        self.assertEqual(mock_save.call_args.kwargs["results"], 2)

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
            departure_time=datetime(2026, 3, 15, 16, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 20, 0, tzinfo=timezone.utc),
        )

        # Outside window: departure at 12:00 (too early)
        Journey.objects.create(
            origin=origin,
            destination=destination,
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
            departure_time=datetime(2026, 3, 15, 13, 0, tzinfo=timezone.utc),
            arrival_time=datetime(2026, 3, 15, 17, 0, tzinfo=timezone.utc),
        )

        # Outside window: arrival at 23:00 (too late)
        Journey.objects.create(
            origin=origin,
            destination=destination,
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
