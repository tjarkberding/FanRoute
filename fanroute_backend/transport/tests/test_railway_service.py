from datetime import datetime, timezone
from unittest.mock import patch, MagicMock, call

from django.test import TestCase

from transport.models import Journey, Station
from transport.services.railway import RailwayService


# ---------------------------------------------------------------------------
# Realistic fixture data
# ---------------------------------------------------------------------------

MOCK_LOCATIONS_RESPONSE = [
    {"type": "station", "id": "8000105", "name": "Frankfurt(Main)Hbf"},
    {"type": "stop", "id": "8000261", "name": "München Hbf"},
    {"type": "poi", "id": "990001", "name": "Some Museum"},  # must be filtered
    {"type": "address", "id": "990002", "name": "Some Street 1"},  # must be filtered
]

MOCK_JOURNEY_RESPONSE = {
    "journeys": [
        {
            "legs": [
                {
                    "origin": {
                        "id": "8000105",
                        "name": "Frankfurt(Main)Hbf",
                        "type": "station",
                    },
                    "destination": {
                        "id": "8000261",
                        "name": "München Hbf",
                        "type": "station",
                    },
                    "departure": "2026-03-15T15:30:00+01:00",
                    "arrival": "2026-03-15T19:45:00+01:00",
                    "line": {"productName": "ICE", "fahrtNr": 1234},
                }
            ]
        },
        {
            "legs": [
                {
                    "origin": {
                        "id": "8000105",
                        "name": "Frankfurt(Main)Hbf",
                        "type": "station",
                    },
                    "destination": {
                        "id": "8000261",
                        "name": "München Hbf",
                        "type": "station",
                    },
                    "departure": "2026-03-15T17:00:00+01:00",
                    "arrival": "2026-03-15T21:10:00+01:00",
                    "line": {"productName": "IC", "fahrtNr": 5678},
                }
            ]
        },
    ]
}


MOCK_LOCATIONS_FRANKFURT = [
    {"type": "station", "id": "8000105", "name": "Frankfurt(Main)Hbf"},
]

MOCK_LOCATIONS_MUNICH = [
    {"type": "station", "id": "8000261", "name": "München Hbf"},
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
            results = self._lookup("Frankfurt", limit=5)

        self.assertIsInstance(results, list)
        self.assertTrue(all("name" in r and "id" in r for r in results))

    def test_lookup_filters_out_poi_and_address(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                raise_for_status=lambda: None,
                json=lambda: MOCK_LOCATIONS_RESPONSE,
            )
            results = self._lookup("Frankfurt", limit=5)

        returned_ids = {r["id"] for r in results}
        self.assertNotIn("990001", returned_ids)  # poi
        self.assertNotIn("990002", returned_ids)  # address
        self.assertEqual(len(results), 2)  # only the two stop/station entries

    def test_lookup_respects_limit_param(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                raise_for_status=lambda: None,
                json=lambda: MOCK_LOCATIONS_RESPONSE,
            )
            self._lookup("Frankfurt", limit=3)

            _, kwargs = mock_get.call_args
            self.assertEqual(kwargs["params"]["results"], 3)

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


# ---------------------------------------------------------------------------
# Tests for get_journeys
# ---------------------------------------------------------------------------


class GetJourneysTestCase(TestCase):
    def setUp(self):
        self.service = RailwayService()

    def _patch_lookup(self, mock_get):
        """Configure mock_get to handle both /locations and /journeys calls.

        The first /locations call (origin) returns Frankfurt, the second
        (destination) returns Munich, so params["from"] and params["to"] are
        distinct and realistic.
        """
        location_call_count = [0]

        def side_effect(url, params=None, **kwargs):
            m = MagicMock()
            m.raise_for_status = lambda: None
            if "/locations" in url:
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

        # Find the /journeys call and inspect its params
        journeys_call = next(
            c for c in mock_get.call_args_list if "/journeys" in c.args[0]
        )
        self.assertIn("departure", journeys_call.kwargs["params"])
        self.assertNotIn("arrival", journeys_call.kwargs["params"])
        self.assertIsInstance(result, list)

    def test_get_journeys_with_arrival_time(self):
        arrival = datetime(2026, 3, 15, 19, 45, tzinfo=timezone.utc)
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            result = self.service.get_journeys(
                "Frankfurt", "München", arrival_time=arrival
            )

        journeys_call = next(
            c for c in mock_get.call_args_list if "/journeys" in c.args[0]
        )
        self.assertIn("arrival", journeys_call.kwargs["params"])
        self.assertNotIn("departure", journeys_call.kwargs["params"])

    def test_get_journeys_defaults_to_now_when_no_time_given(self):
        fixed_now = datetime(2026, 3, 15, 12, 0, 0)
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            with patch("transport.services.railway.datetime") as mock_dt:
                mock_dt.now.return_value = fixed_now
                self.service.get_journeys("Frankfurt", "München")

        journeys_call = next(
            c for c in mock_get.call_args_list if "/journeys" in c.args[0]
        )
        self.assertIn("departure", journeys_call.kwargs["params"])
        self.assertEqual(
            journeys_call.kwargs["params"]["departure"],
            fixed_now.isoformat(),
        )

    def test_get_journeys_uses_station_ids_in_params(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys("Frankfurt", "München")

        journeys_call = next(
            c for c in mock_get.call_args_list if "/journeys" in c.args[0]
        )
        params = journeys_call.kwargs["params"]
        self.assertEqual(params["from"], "8000105")
        self.assertEqual(params["to"], "8000261")

    def test_get_journeys_constructs_correct_url(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys("Frankfurt", "München")

        journeys_call = next(
            c for c in mock_get.call_args_list if "/journeys" in c.args[0]
        )
        self.assertEqual(journeys_call.args[0], "https://v6.db.transport.rest/journeys")

    def test_get_journeys_respects_results_param(self):
        with patch("transport.services.railway.requests.get") as mock_get:
            self._patch_lookup(mock_get)
            self.service.get_journeys("Frankfurt", "München", results=3)

        journeys_call = next(
            c for c in mock_get.call_args_list if "/journeys" in c.args[0]
        )
        self.assertEqual(journeys_call.kwargs["params"]["results"], 3)

    def test_get_journeys_propagates_api_error(self):
        def side_effect(url, params=None, **kwargs):
            m = MagicMock()
            if "/locations" in url:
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
        self.assertEqual(result, MOCK_JOURNEY_RESPONSE["journeys"])

    def test_get_journeys_returns_empty_list_when_key_missing(self):
        def side_effect(url, params=None, **kwargs):
            m = MagicMock()
            m.raise_for_status = lambda: None
            if "/locations" in url:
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
        mock_api_data = MOCK_JOURNEY_RESPONSE["journeys"]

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
        origin = Station.objects.create(ibnr="8000105", name="Frankfurt(Main)Hbf")
        destination = Station.objects.create(ibnr="8000261", name="München Hbf")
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
        ibnr=origin_ibnr, defaults={"name": f"Station {origin_ibnr}"}
    )
    destination, _ = Station.objects.get_or_create(
        ibnr=dest_ibnr, defaults={"name": f"Station {dest_ibnr}"}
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

    def test_uses_existing_journeys_when_cache_is_sufficient(self):
        # Create 5 matching journeys in the DB
        for hour in range(15, 20):
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(self.service, "get_and_save_journeys") as mock_save:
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
            self.service, "get_and_save_journeys", return_value=[]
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
            self.service, "get_and_save_journeys", return_value=[]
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

        with patch.object(self.service, "get_and_save_journeys", return_value=[]):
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

        with patch.object(self.service, "get_and_save_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=5,
            )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].origin.ibnr, "8000105")

    def test_orders_results_by_arrival_time_descending(self):
        for hour in [15, 18, 17, 16]:
            _make_db_journey(
                "8000105",
                "8000261",
                datetime(2026, 3, 15, hour, 0, tzinfo=timezone.utc),
            )

        with patch.object(self.service, "get_and_save_journeys", return_value=[]):
            result = self.service.get_or_fetch_journeys(
                "Station 8000105",
                "Station 8000261",
                self.earliest,
                self.latest,
                max_results=4,
            )

        arrival_hours = [j.arrival_time.hour for j in result]
        self.assertEqual(arrival_hours, sorted(arrival_hours, reverse=True))
