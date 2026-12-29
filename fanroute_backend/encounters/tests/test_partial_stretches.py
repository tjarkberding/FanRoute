from datetime import datetime, timedelta, timezone

from django.test import TestCase

from encounters.services.encounter_finder import find_encounter_stretches, find_encounters_for_trip
from football.models import Match, Team
from transport.models import Journey, Leg, LegStop, Station, Trip


class PartialStretchTests(TestCase):
    def setUp(self):
        self.start = datetime(2025, 3, 15, 10, tzinfo=timezone.utc)
        self.stations = [
            Station.objects.create(name=letter, stop_id=letter) for letter in "ABCDE"
        ]
        home = Team.objects.create(name="Home", hometown="Home")
        away = Team.objects.create(name="Away", hometown="Away")
        match = Match.objects.create(
            external_id=1, home_team=home, away_team=away, kickoff=self.start
        )
        self.user = Trip.objects.create(
            trip_type=Trip.TripType.USER, origin="A", destination="E",
            travel_date=self.start.date(),
        )
        self.fans = Trip.objects.create(
            trip_type=Trip.TripType.AWAY, origin="A", destination="E",
            travel_date=self.start.date(), match=match,
        )

    def journey(self, start, end, *, loaded=True, train="1"):
        journey = Journey.objects.create(
            origin=self.stations[start], destination=self.stations[end],
            departure_time=self.start + timedelta(minutes=10 * start),
            arrival_time=self.start + timedelta(minutes=10 * end),
        )
        leg = Leg.objects.create(
            journey=journey, origin=journey.origin, destination=journey.destination,
            departure_time=journey.departure_time, arrival_time=journey.arrival_time,
            train_type="RE", train_number=train, stops_loaded=loaded,
        )
        if loaded:
            for sequence, index in enumerate(range(start + 1, end)):
                time = self.start + timedelta(minutes=10 * index)
                LegStop.objects.create(
                    leg=leg, station=self.stations[index], sequence=sequence,
                    arrival_time=time, departure_time=time,
                )
        return journey, leg

    def test_partial_overlap_is_clipped_without_mutating_the_saved_leg(self):
        user, original = self.journey(0, 3)
        fan, _ = self.journey(1, 4)
        self.user.journeys.add(user)
        self.fans.journeys.add(fan)

        result = find_encounters_for_trip(self.user.pk)

        self.assertEqual(len(result), 1)
        clipped = result[0]["legs"][0]
        self.assertEqual((clipped.origin, clipped.destination), tuple(self.stations[1:4:2]))
        self.assertEqual(clipped.departure_time, self.start + timedelta(minutes=10))
        self.assertEqual(clipped.arrival_time, self.start + timedelta(minutes=30))
        original.refresh_from_db()
        self.assertEqual(
            (original.origin, original.destination), (self.stations[0], self.stations[3])
        )

    def test_single_shared_stop_and_legacy_partial_do_not_match(self):
        first, _ = self.journey(0, 2)
        touching, _ = self.journey(2, 4)
        legacy, _ = self.journey(1, 3, loaded=False)
        self.assertEqual(find_encounter_stretches(first, touching), [])
        self.assertEqual(find_encounter_stretches(first, legacy), [])

    def test_partial_intersection_counts_coverage(self):
        user, _ = self.journey(0, 4)
        first, _ = self.journey(0, 3)
        second, _ = self.journey(1, 4)
        self.user.journeys.add(user)
        self.fans.journeys.add(first, second)

        results = find_encounters_for_trip(self.user.pk)
        by_bounds = {
            (result["legs"][0].origin.name, result["legs"][-1].destination.name): result
            for result in results
        }
        self.assertEqual(set(by_bounds), {("A", "D"), ("B", "E"), ("B", "D")})
        self.assertEqual(by_bounds["B", "D"]["coverage"], {"included": 2, "total": 2})

    def test_exact_legacy_match_and_loaded_empty_are_not_partial_evidence(self):
        user, original = self.journey(0, 3)
        exact_legacy, _ = self.journey(0, 3, loaded=False)
        empty, _ = self.journey(1, 4)
        empty_leg = empty.legs.get()
        empty_leg.stops.all().delete()
        self.assertEqual(find_encounter_stretches(user, empty), [])
        self.user.journeys.add(user)
        self.fans.journeys.add(exact_legacy)
        results = find_encounters_for_trip(self.user.pk)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["legs"], [original])

    def test_missing_train_number_cannot_establish_partial_match(self):
        first, _ = self.journey(0, 3, train="")
        second, _ = self.journey(1, 4, train="")
        self.assertEqual(find_encounter_stretches(first, second), [])
        same_bounds, _ = self.journey(0, 3, train="")
        self.assertEqual(len(find_encounter_stretches(first, same_bounds)), 1)
        legacy, _ = self.journey(0, 3, loaded=False, train="")
        self.assertEqual(len(find_encounter_stretches(first, legacy)), 1)

    def test_identical_leg_with_missing_stop_arrival_keeps_whole_stretch(self):
        first, first_leg = self.journey(0, 3)
        second, second_leg = self.journey(0, 3)
        for leg in (first_leg, second_leg):
            stop = leg.stops.get(station=self.stations[1])
            stop.arrival_time = None
            stop.save()

        stretches = find_encounter_stretches(first, second)

        self.assertEqual(len(stretches), 1)
        self.assertEqual(
            (stretches[0][0][0].origin, stretches[0][0][0].destination),
            (self.stations[0], self.stations[3]),
        )

    def test_identical_leg_with_repeated_consecutive_station_keeps_whole_stretch(self):
        first, first_leg = self.journey(0, 3)
        second, _ = self.journey(0, 3)
        repeated = first_leg.stops.get(station=self.stations[1])
        repeated.station = self.stations[0]
        repeated.save()
        second_leg = second.legs.get()
        repeated = second_leg.stops.get(station=self.stations[1])
        repeated.station = self.stations[0]
        repeated.save()

        stretches = find_encounter_stretches(first, second)

        self.assertEqual(len(stretches), 1)
        self.assertEqual(
            (stretches[0][0][0].origin, stretches[0][0][0].destination),
            (self.stations[0], self.stations[3]),
        )

    def test_legacy_exact_option_does_not_claim_unverified_partial_coverage(self):
        user, _ = self.journey(0, 4)
        legacy, _ = self.journey(0, 4, loaded=False)
        shorter, _ = self.journey(0, 3)
        self.user.journeys.add(user)
        self.fans.journeys.add(legacy, shorter)
        results = find_encounters_for_trip(self.user.pk)
        by_destination = {result["legs"][-1].destination.name: result for result in results}
        self.assertEqual(set(by_destination), {"D", "E"})
        self.assertEqual(by_destination["D"]["coverage"], {"included": 1, "total": 2})
        self.assertEqual(by_destination["E"]["coverage"], {"included": 1, "total": 2})

    def test_duplicate_legacy_and_loaded_options_use_one_representative(self):
        user, _ = self.journey(1, 3)
        legacy, _ = self.journey(0, 4, loaded=False)
        loaded, _ = self.journey(0, 4)
        self.user.journeys.add(user)
        self.fans.journeys.add(legacy, loaded)

        results = find_encounters_for_trip(self.user.pk)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["coverage"], {"included": 1, "total": 1})
        self.assertEqual(results[0]["fan_options"], [
            {"journey": legacy, "includes_stretch": True},
        ])

    def test_duplicate_user_option_preserves_first_journey_and_leg_identity(self):
        legacy, original = self.journey(0, 4, loaded=False)
        loaded, _ = self.journey(0, 4)
        fan, _ = self.journey(1, 3)
        self.user.journeys.add(legacy, loaded)
        self.fans.journeys.add(fan)

        results = find_encounters_for_trip(self.user.pk)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["journey_ids"], [legacy.pk])
        self.assertEqual(results[0]["legs"][0].pk, original.pk)
        self.assertEqual(results[0]["legs"][0].journey_id, legacy.pk)
        self.assertEqual([stop.station.name for stop in results[0]["legs"][0].stops.all()], ["C"])
        original.refresh_from_db()
        self.assertFalse(original.stops_loaded)

    def test_dwell_mismatch_splits_shared_intervals(self):
        first, _ = self.journey(0, 4)
        second, leg = self.journey(0, 4)
        stop = leg.stops.get(station=self.stations[2])
        stop.departure_time += timedelta(minutes=1)
        stop.save()
        stretches = find_encounter_stretches(first, second)
        self.assertEqual(
            [(s[0][0].origin.name, s[0][0].destination.name) for s in stretches],
            [("A", "C"), ("D", "E")],
        )

    def test_transfer_requires_both_sides_to_reach_the_change(self):
        first, _ = self.journey(0, 3)
        second, _ = self.journey(1, 3)
        for journey in (first, second):
            Leg.objects.create(
                journey=journey, origin=self.stations[3], destination=self.stations[4],
                departure_time=self.start + timedelta(minutes=35),
                arrival_time=self.start + timedelta(minutes=40),
                train_type="RE", train_number="2", sequence=1, stops_loaded=True,
            )
        stretches = find_encounter_stretches(first, second)
        self.assertEqual([len(stretch) for stretch in stretches], [2])
        self.assertEqual(stretches[0][0][0].origin, self.stations[1])

        leg = second.legs.first()
        leg.destination = self.stations[2]
        leg.arrival_time = self.start + timedelta(minutes=20)
        leg.stops.filter(station=self.stations[2]).delete()
        leg.save()
        stretches = find_encounter_stretches(first, second)
        self.assertEqual([len(stretch) for stretch in stretches], [1, 1])

    def test_clipped_intermediate_stops_and_original_cache_are_independent(self):
        first, _ = self.journey(0, 4)
        second, _ = self.journey(1, 3)
        pair = find_encounter_stretches(first, second)[0][0]
        self.assertEqual([stop.station.name for stop in pair[0].stops.all()], ["C"])
        self.assertEqual(pair[0].origin.name, "B")
        self.assertEqual(first.legs.get().origin.name, "A")
