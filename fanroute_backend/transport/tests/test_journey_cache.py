from datetime import date, datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from transport.models import Journey, Leg, Trip
from transport.services.railway import MalformedTransitousResponse, RailwayService
from transport.tests.fake_transitous import (
    FRANKFURT_TIEF, FakeTransitous, itinerary,
)


def utc(hour, minute=0):
    return datetime(2026, 3, 15, hour, minute, tzinfo=timezone.utc)


def three_itineraries(**kwargs):
    return [
        itinerary(f"2026-03-15T{hour}:00:00Z", f"2026-03-15T{hour + 4}:00:00Z", **kwargs)
        for hour in (12, 13, 14)
    ]


class JourneyCacheTestCase(TestCase):
    def search(self, api, origin="Frankfurt", destination="Munich", **kwargs):
        kwargs = {"earliest_time": utc(14), "latest_time": utc(22), **kwargs}
        with patch("transport.services.railway.requests.get", side_effect=api):
            return RailwayService().get_or_fetch_journeys(origin, destination, **kwargs)

    def test_existing_journey_is_enriched_and_cache_requires_loaded_stops(self):
        data = itinerary()
        del data["legs"][0]["intermediateStops"]
        api = FakeTransitous([data])
        first = self.search(api)
        leg = first[0].legs.get()
        self.assertFalse(leg.stops_loaded)

        data["legs"][0]["intermediateStops"] = [
            {
                "stopId": "feed_de:08111:123:1:2", "name": "Stuttgart",
                "scheduledArrival": "2026-03-15T16:00:00Z",
                "scheduledDeparture": "2026-03-15T16:02:00Z",
                "arrival": "2026-03-15T16:05:00Z",
            },
            {
                "stopId": "platform", "parentId": "de:08121:456:1:1", "name": "Ulm",
                "scheduledDeparture": "2026-03-15T17:00:00Z",
            },
        ]
        refreshed = self.search(api)
        self.assertEqual(refreshed[0].pk, first[0].pk)
        leg.refresh_from_db()
        self.assertTrue(leg.stops_loaded)
        stops = list(leg.stops.all())
        self.assertEqual([s.station.stop_id for s in stops], ["de:08111:123", "de:08121:456"])
        self.assertEqual([s.sequence for s in stops], [0, 1])
        self.assertEqual(stops[0].arrival_time, utc(16))
        self.assertEqual(stops[0].departure_time, utc(16, 2))
        self.assertIsNone(stops[1].arrival_time)
        self.assertEqual(stops[1].departure_time, utc(17))
        self.search(api)
        self.assertEqual(len(api.params_for("/v6/plan")), 2)

    def test_empty_intermediate_stops_are_cacheable(self):
        data = itinerary()
        data["legs"][0]["intermediateStops"] = []
        api = FakeTransitous([data])
        journey = self.search(api)[0]
        self.assertTrue(journey.legs.get().stops_loaded)
        self.search(api)
        self.assertEqual(len(api.params_for("/v6/plan")), 1)

    def test_refresh_replaces_stops_and_falls_back_to_actual_times(self):
        data = itinerary()
        data["legs"][0]["intermediateStops"] = [
            {"stopId": "old", "name": "Old", "scheduledArrival": "2026-03-15T16:00:00Z"}
        ]
        api = FakeTransitous([data])
        first = self.search(api)[0]
        data["legs"][0]["intermediateStops"] = [
            {"stopId": "new", "name": "New", "arrival": "2026-03-15T17:00:00Z",
             "departure": "2026-03-15T17:02:00Z"}
        ]
        refreshed = self.search(api, force_refresh=True)[0]
        self.assertEqual(first.pk, refreshed.pk)
        stop = refreshed.legs.get().stops.get()
        self.assertEqual(stop.station.stop_id, "new")
        self.assertEqual((stop.arrival_time, stop.departure_time), (utc(17), utc(17, 2)))

    def test_invalid_stops_do_not_replace_cached_journey(self):
        data = itinerary()
        api = FakeTransitous([data])
        journey = self.search(api)[0]
        for invalid in (
            None, {}, [{}], [{"stopId": "x", "scheduledArrival": "not a time"}],
            [{"stopId": "x", "arrival": "2026-03-15T16:00:00"}],
        ):
            with self.subTest(invalid=invalid):
                data["legs"][0]["intermediateStops"] = invalid
                with self.assertRaises(MalformedTransitousResponse):
                    self.search(api, force_refresh=True)
        self.assertEqual(self.search(api)[0].pk, journey.pk)
        self.assertTrue(journey.legs.get().stops_loaded)

    def test_refresh_without_stop_list_preserves_previously_loaded_stops(self):
        data = itinerary()
        data["legs"][0]["intermediateStops"] = [
            {"stopId": "middle", "name": "Middle", "scheduledArrival": "2026-03-15T16:00:00Z"}
        ]
        api = FakeTransitous([data])
        journey = self.search(api)[0]
        del data["legs"][0]["intermediateStops"]
        self.search(api, force_refresh=True)
        leg = journey.legs.get()
        self.assertTrue(leg.stops_loaded)
        self.assertEqual(leg.stops.get().station.stop_id, "middle")

    def test_journey_from_another_station_of_the_city_is_found_and_cached(self):
        # Frankfurt Hbf tief is a different station from the searched Frankfurt Hbf.
        api = FakeTransitous(three_itineraries(origin=FRANKFURT_TIEF))
        first = self.search(api)
        second = self.search(api)
        self.assertEqual([j.origin.stop_id for j in first], ["de:06412:7010"] * 3)
        self.assertEqual([j.pk for j in second], [j.pk for j in first])
        self.assertEqual(len(api.params_for("/v6/plan")), 1)

    def test_journey_place_with_only_parent_id_is_saved(self):
        api = FakeTransitous([itinerary(
            origin={"parentId": "de:06412:10", "name": "Frankfurt"},
            destination={"parentId": "de:09162:100", "name": "München"},
        )])
        journey = self.search(api)[0]
        self.assertEqual(journey.origin.stop_id, "de:06412:10")
        self.assertEqual(journey.destination.stop_id, "de:09162:100")

    def test_journey_place_without_name_is_saved_as_unknown(self):
        api = FakeTransitous([itinerary(origin={"parentId": "de:06412:10"})])
        self.assertEqual(self.search(api)[0].origin.name, "Unknown")

    def test_journey_place_without_station_id_is_rejected(self):
        for origin in ({"name": "Frankfurt"}, {"stopId": "", "parentId": ""}):
            with self.subTest(origin=origin):
                with self.assertRaises(MalformedTransitousResponse):
                    self.search(FakeTransitous([itinerary(origin=origin)]))

    def test_journey_place_with_non_string_name_is_rejected(self):
        for name in (None, 42, []):
            with self.subTest(name=name):
                api = FakeTransitous([itinerary(origin={"parentId": "de:06412:10", "name": name})])
                with self.assertRaises(MalformedTransitousResponse):
                    self.search(api)

    def test_cache_does_not_answer_for_other_cities(self):
        api = FakeTransitous(three_itineraries())
        self.search(api)
        api.itineraries = []
        self.assertEqual(self.search(api, origin="Munich", destination="Frankfurt"), [])

    def test_repeating_a_search_with_few_journeys_does_not_ask_the_api_again(self):
        api = FakeTransitous([itinerary()])
        first = self.search(api)
        second = self.search(api)
        self.assertEqual(len(second), 1)
        self.assertEqual([j.pk for j in second], [j.pk for j in first])
        self.assertEqual(len(api.params_for("/v6/plan")), 1)

    def test_a_different_window_asks_the_api_again(self):
        api = FakeTransitous([itinerary()])
        self.search(api)
        self.search(api, latest_time=utc(23))
        self.assertEqual(len(api.params_for("/v6/plan")), 2)

    def test_a_search_that_found_nothing_is_tried_again(self):
        api = FakeTransitous([])
        self.search(api)
        api.itineraries = [itinerary()]
        self.assertEqual(len(self.search(api)), 1)

    def test_refresh_creates_no_duplicates_and_keeps_the_user_trip_options(self):
        api = FakeTransitous(three_itineraries())
        first = self.search(api)
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER, origin="Frankfurt", destination="Munich",
            travel_date=date(2026, 3, 15),
        )
        trip.journeys.set(first)

        refreshed = self.search(api, force_refresh=True)

        self.assertEqual({j.pk for j in refreshed}, {j.pk for j in first})
        self.assertEqual(Journey.objects.count(), 3)
        self.assertEqual(Leg.objects.count(), 3)
        self.assertEqual({j.pk for j in trip.journeys.all()}, {j.pk for j in first})

    def test_topping_up_a_partial_cache_asks_for_a_full_result_set(self):
        # The API answers the same time with the same trains first, so asking only
        # for the missing number would never find a new one.
        everything = three_itineraries()
        api = FakeTransitous(everything[:1])
        self.search(api)
        api.itineraries = everything
        result = self.search(api, latest_time=utc(23))
        self.assertEqual(api.params_for("/v6/plan")[-1]["numItineraries"], 3)
        self.assertEqual(len(result), 3)
        self.assertEqual(Journey.objects.count(), 3)

    def test_same_train_with_different_legs_is_a_separate_journey(self):
        api = FakeTransitous([itinerary(), itinerary(), itinerary(train="IC 1107")])
        self.assertEqual(len(self.search(api)), 2)

    def test_journeys_saved_directly_are_reused_by_a_search(self):
        api = FakeTransitous(three_itineraries(origin=FRANKFURT_TIEF))
        with patch("transport.services.railway.requests.get", side_effect=api):
            saved = RailwayService().get_and_save_journeys("Frankfurt", "Munich")
        found = self.search(api)
        self.assertEqual({j.pk for j in found}, {j.pk for j in saved})
        self.assertEqual(Journey.objects.count(), 3)

    def test_another_search_is_not_answered_with_cached_rows_of_an_earlier_one(self):
        api = FakeTransitous(three_itineraries())
        self.search(api, mode="departure", earliest_time=utc(12))
        api.itineraries = [itinerary("2026-03-15T08:00:00Z", "2026-03-15T12:00:00Z")]

        # The earlier answer's trains lie in this wide window too, but never answered it.
        result = self.search(api, mode="departure", earliest_time=utc(8))

        self.assertEqual([j.departure_time for j in result], [utc(8)])
        self.assertEqual(len(api.params_for("/v6/plan")), 2)

    def test_refresh_returns_only_the_fresh_answer_and_keeps_chosen_journeys(self):
        api = FakeTransitous(three_itineraries())
        first = self.search(api)
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER, origin="Frankfurt", destination="Munich",
            travel_date=date(2026, 3, 15),
        )
        trip.journeys.set(first)
        # The 13:00 and 14:00 trains are withdrawn and a 15:00 train replaces them.
        api.itineraries = [
            three_itineraries()[0],
            itinerary("2026-03-15T15:00:00Z", "2026-03-15T19:00:00Z"),
        ]

        refreshed = self.search(api, force_refresh=True)
        repeated = self.search(api)

        self.assertEqual([j.departure_time for j in refreshed], [utc(15), utc(12)])
        self.assertEqual([j.pk for j in repeated], [j.pk for j in refreshed])
        self.assertEqual({j.pk for j in trip.journeys.all()}, {j.pk for j in first})

    def test_a_refresh_that_finds_nothing_discards_the_earlier_answer(self):
        api = FakeTransitous(three_itineraries())
        self.search(api)
        api.itineraries = []
        self.assertEqual(self.search(api, force_refresh=True), [])
        self.assertEqual(self.search(api), [])

    def test_a_different_result_count_is_a_different_search(self):
        api = FakeTransitous(three_itineraries())
        self.search(api)
        self.assertEqual(len(self.search(api, max_results=2)), 2)
        self.assertEqual(len(self.search(api)), 3)
        self.assertEqual(len(api.params_for("/v6/plan")), 2)

    def test_a_delay_does_not_change_the_identity_of_a_journey(self):
        def delayed_by(minutes):
            data = itinerary(
                f"2026-03-15T15:{minutes:02}:00Z", f"2026-03-15T19:{minutes:02}:00Z"
            )
            data["legs"][0]["scheduledStartTime"] = "2026-03-15T15:00:00Z"
            data["legs"][0]["scheduledEndTime"] = "2026-03-15T19:00:00Z"
            return data

        api = FakeTransitous([delayed_by(0)])
        punctual = self.search(api)
        api.itineraries = [delayed_by(7)]

        delayed = self.search(api, force_refresh=True)

        self.assertEqual([j.pk for j in delayed], [j.pk for j in punctual])
        self.assertEqual(delayed[0].legs.get().departure_time, utc(15))
        self.assertEqual(delayed[0].arrival_time, utc(19))
        self.assertEqual(Journey.objects.count(), 1)
