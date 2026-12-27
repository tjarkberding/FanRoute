from datetime import timedelta
from fractions import Fraction

from django.db.models import Prefetch

from transport.models import Journey, Leg, Trip


def _stretches(legs_a: list[Leg], legs_b: list[Leg]) -> list[list[tuple[Leg, Leg]]]:
    """Find every maximal contiguous shared stretch, including overlapping alignments."""
    stretches = []
    for i, leg_a in enumerate(legs_a):
        for j, leg_b in enumerate(legs_b):
            if not leg_a.matches(leg_b):
                continue
            if i and j and legs_a[i - 1].matches(legs_b[j - 1]):
                continue
            stretch = []
            offset = 0
            while (
                i + offset < len(legs_a)
                and j + offset < len(legs_b)
                and legs_a[i + offset].matches(legs_b[j + offset])
            ):
                stretch.append((legs_a[i + offset], legs_b[j + offset]))
                offset += 1
            stretches.append(stretch)
    return stretches


def find_encounter_stretches(
    journey_a: Journey, journey_b: Journey
) -> list[list[tuple[Leg, Leg]]]:
    """Return all maximal consecutive shared Leg stretches for two Journeys."""
    return _stretches(
        list(journey_a.legs.order_by("sequence", "pk")),
        list(journey_b.legs.order_by("sequence", "pk")),
    )


def _distinct_options(trip: Trip) -> list[tuple[Journey, list[Leg], tuple]]:
    options = []
    seen = set()
    for journey in trip.journeys.all():
        legs = list(journey.legs.all())
        if not legs:
            continue
        signature = tuple(leg.identity for leg in legs)
        if signature not in seen:
            seen.add(signature)
            options.append((journey, legs, signature))
    return options


def _intersections(first: tuple, second: tuple) -> set[tuple]:
    """Find maximal contiguous intersections of two stretches."""
    result = set()
    for i, leg in enumerate(first):
        for j, other_leg in enumerate(second):
            if leg != other_leg or (i and j and first[i - 1] == second[j - 1]):
                continue
            end = 0
            while (
                i + end < len(first)
                and j + end < len(second)
                and first[i + end] == second[j + end]
            ):
                end += 1
            result.add(first[i : i + end])
    return result


def _contains(option: tuple, stretch: tuple) -> bool:
    return any(
        option[i : i + len(stretch)] == stretch
        for i in range(len(option) - len(stretch) + 1)
    )


def find_encounters_for_trip(trip_id: int) -> list[dict]:
    """Calculate Encounters without persisting results.

    Considers Fan group Trips dated from one day before to one day after this Trip.

    Identical journey options are represented by their lowest-id journey.
    Besides pairwise maximal stretches, include their nonempty contiguous
    intersections so that different option coverage is visible.
    """
    journeys = Journey.objects.order_by("pk").prefetch_related(
        Prefetch("legs", queryset=Leg.objects.order_by("sequence", "pk"))
    )
    prefetch = Prefetch("journeys", queryset=journeys)
    trip = Trip.objects.prefetch_related(prefetch).get(pk=trip_id)
    other_trips = (
        Trip.objects.filter(
            trip_type=Trip.TripType.AWAY,
            travel_date__range=(
                trip.travel_date - timedelta(days=1),
                trip.travel_date + timedelta(days=1),
            ),
        )
        .exclude(pk=trip_id)
        .order_by("pk")
        .prefetch_related(prefetch)
    )
    user_options = _distinct_options(trip)
    results: list[dict] = []

    for other_trip in other_trips:
        fan_options = _distinct_options(other_trip)
        stretches: set[tuple] = set()
        for _, user_legs, _ in user_options:
            for _, fan_legs, _ in fan_options:
                for pairs in _stretches(user_legs, fan_legs):
                    stretches.add(tuple(user_leg.identity for user_leg, _ in pairs))

        # Closing under intersection also finds overlap shared by three or more
        # options, even when it is not itself a pairwise maximal stretch.
        pending = list(stretches)
        while pending:
            stretch = pending.pop()
            for other in list(stretches):
                for intersection in _intersections(stretch, other):
                    if intersection not in stretches:
                        stretches.add(intersection)
                        pending.append(intersection)

        for stretch in stretches:
            legs = None
            for _, user_legs, signature in user_options:
                for index in range(len(signature) - len(stretch) + 1):
                    if signature[index : index + len(stretch)] == stretch:
                        legs = user_legs[index : index + len(stretch)]
                        break
                if legs is not None:
                    break
            options: list[dict] = [
                {"journey": journey, "includes_stretch": _contains(signature, stretch)}
                for journey, _, signature in fan_options
            ]
            journey_ids = [
                journey.pk for journey, _, signature in user_options
                if _contains(signature, stretch)
            ]
            included = sum(option["includes_stretch"] for option in options)
            results.append(
                {
                    "other_trip": other_trip,
                    "legs": legs,
                    "journey_ids": journey_ids,
                    "fan_options": options,
                    "coverage": {"included": included, "total": len(options)},
                }
            )

    results.sort(
        key=lambda result: (
            -Fraction(result["coverage"]["included"], result["coverage"]["total"]),
            result["legs"][0].departure_time,
            result["legs"][0].journey_id,
            result["legs"][0].sequence,
            result["legs"][-1].arrival_time,
            result["other_trip"].pk,
            tuple(leg.pk for leg in result["legs"]),
        )
    )
    return results


def find_encounters_for_away_trip(away_trip_id: int) -> list[dict]:
    """Backward-compatible alias for the read-only calculation."""
    return find_encounters_for_trip(away_trip_id)
