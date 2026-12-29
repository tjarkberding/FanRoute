from copy import copy
from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction

from django.db.models import Prefetch

from transport.models import Journey, Leg, LegStop, Station, Trip


@dataclass(frozen=True)
class _Point:
    station: Station
    arrival: datetime | None
    departure: datetime | None
    stop: LegStop | None = None


def _points(leg: Leg) -> tuple[_Point, ...]:
    cached = getattr(leg, "_encounter_points", None)
    if cached is not None:
        return cached
    stops = leg.stops.all() if leg.stops_loaded else ()
    return (
        _Point(leg.origin, None, leg.departure_time),
        *(_Point(stop.station, stop.arrival_time, stop.departure_time, stop) for stop in stops),
        _Point(leg.destination, leg.arrival_time, None),
    )


def _clip(leg: Leg, points: tuple[_Point, ...], start: int, end: int) -> Leg:
    if start == 0 and end == len(points) - 1:
        return leg
    clipped = copy(leg)
    clipped._state = copy(leg._state)
    clipped._state.fields_cache = leg._state.fields_cache.copy()
    clipped.origin = points[start].station
    clipped.destination = points[end].station
    departure, arrival = points[start].departure, points[end].arrival
    assert departure is not None and arrival is not None
    clipped.departure_time = departure
    clipped.arrival_time = arrival
    clipped._encounter_points = points[start : end + 1]  # type: ignore[attr-defined]
    clipped._prefetched_objects_cache = {  # type: ignore[attr-defined]
        **getattr(leg, "_prefetched_objects_cache", {}),
        "stops": [point.stop for point in points[start + 1 : end] if point.stop is not None],
    }
    return clipped


def _edge(points: tuple[_Point, ...], index: int) -> tuple | None:
    first, last = points[index : index + 2]
    if (first.station.pk == last.station.pk or first.departure is None
            or last.arrival is None):
        return None
    return (first.station.pk, last.station.pk, first.departure, last.arrival)


def _parts(a: Leg, b: Leg) -> list[tuple[int, int, int, int, Leg, Leg]]:
    """Find maximal matching consecutive stop intervals in one pair of Legs."""
    if (a.train_type, a.train_number) != (b.train_type, b.train_number):
        return []
    pa, pb = _points(a), _points(b)
    # Missing stop data supports only the historical exact Leg match.
    if not a.stops_loaded or not b.stops_loaded:
        if a.matches(b) and a.origin_id != a.destination_id:
            return [(0, len(pa) - 1, 0, len(pb) - 1, a, b)]
        return []
    if not a.train_number:
        return []
    result = []
    for i in range(len(pa) - 1):
        for j in range(len(pb) - 1):
            edge = _edge(pa, i)
            if edge is None or edge != _edge(pb, j):
                continue
            if i and j and _edge(pa, i - 1) is not None and _edge(pa, i - 1) == _edge(pb, j - 1):
                continue
            length = 1
            while i + length < len(pa) - 1 and j + length < len(pb) - 1:
                edge = _edge(pa, i + length)
                if edge is None or edge != _edge(pb, j + length):
                    break
                length += 1
            result.append((i, i + length, j, j + length,
                           _clip(a, pa, i, i + length), _clip(b, pb, j, j + length)))
    return result


def _stretches(legs_a: list[Leg], legs_b: list[Leg]) -> list[list[tuple[Leg, Leg]]]:
    """Find maximal shared stretches, joining only complete mutual transfers."""
    parts = {
        (i, j): _parts(a, b)
        for i, a in enumerate(legs_a) for j, b in enumerate(legs_b)
    }
    result = []

    def extend(i, j, part, prefix):
        start_a, end_a, start_b, end_b, a, b = part
        stretch = [*prefix, (a, b)]
        successors = []
        if end_a == len(_points(legs_a[i])) - 1 and end_b == len(_points(legs_b[j])) - 1:
            successors = [p for p in parts.get((i + 1, j + 1), []) if p[0] == 0 and p[2] == 0]
        if successors:
            for successor in successors:
                extend(i + 1, j + 1, successor, stretch)
        else:
            result.append(stretch)

    for (i, j), entries in parts.items():
        for part in entries:
            if part[0] == 0 and part[2] == 0 and i and j:
                predecessors = parts.get((i - 1, j - 1), [])
                if any(p[1] == len(_points(legs_a[i - 1])) - 1
                       and p[3] == len(_points(legs_b[j - 1])) - 1 for p in predecessors):
                    continue
            extend(i, j, part, [])
    return result


def _leg_queryset():
    return (
        Leg.objects.order_by("sequence", "pk")
        .select_related("origin", "destination")
        .prefetch_related(
            Prefetch(
                "stops",
                queryset=LegStop.objects.select_related("station").order_by("sequence", "pk"),
            )
        )
    )


def find_encounter_stretches(
    journey_a: Journey, journey_b: Journey
) -> list[list[tuple[Leg, Leg]]]:
    """Return all maximal consecutive shared Leg stretches for two Journeys."""
    return _stretches(
        list(_leg_queryset().filter(journey=journey_a)),
        list(_leg_queryset().filter(journey=journey_b)),
    )


def _leg_key(leg: Leg) -> tuple:
    points = _points(leg)
    return (leg.identity, tuple((p.station.pk, p.arrival, p.departure) for p in points[1:-1]))


def _stretch_key(legs: list[Leg]) -> tuple:
    return tuple(_leg_key(leg) for leg in legs)


def _distinct_options(trip: Trip) -> list[tuple[Journey, list[Leg], tuple]]:
    options: list[tuple[Journey, list[Leg], tuple]] = []
    seen: dict[tuple, int] = {}
    for journey in trip.journeys.all():
        legs = list(journey.legs.all())
        if not legs:
            continue
        signature = tuple(leg.identity for leg in legs)
        if signature not in seen:
            seen[signature] = len(options)
            options.append((journey, legs, signature))
            continue
        _, representative, _ = options[seen[signature]]
        for index, (original, duplicate) in enumerate(zip(representative, legs, strict=True)):
            if not original.stops_loaded and duplicate.stops_loaded:
                # The first Journey remains the representative; another copy of
                # the exact same Leg can fill in stop evidence it did not retain.
                enriched = copy(original)
                enriched.stops_loaded = True
                enriched._encounter_points = _points(duplicate)  # type: ignore[attr-defined]
                enriched._prefetched_objects_cache = {  # type: ignore[attr-defined]
                    **getattr(original, "_prefetched_objects_cache", {}),
                    "stops": list(duplicate.stops.all()),
                }
                representative[index] = enriched
    return options


def _representative(pairs: list[tuple[Leg, Leg]]) -> list[Leg]:
    # Exact legacy matches can borrow the known stop path from the other side.
    return [b if not a.stops_loaded and b.stops_loaded else a for a, b in pairs]


def _matching_legs(option: list[Leg], stretch: list[Leg]) -> list[Leg] | None:
    for pairs in _stretches(option, stretch):
        matching = [b for _, b in pairs]
        if len(matching) == len(stretch) and all(
            actual.identity == expected.identity
            for actual, expected in zip(matching, stretch, strict=True)
        ):
            return [a for a, _ in pairs]
    return None


def _add_stretch(stretches: dict, pending: list, legs: list[Leg]) -> None:
    key = _stretch_key(legs)
    if key not in stretches:
        stretches[key] = legs
        pending.append(legs)


def find_encounters_for_trip(trip_id: int) -> list[dict]:
    """Calculate Encounters and option coverage without persisting results."""
    journeys = Journey.objects.order_by("pk").prefetch_related(
        Prefetch("legs", queryset=_leg_queryset())
    )
    prefetch = Prefetch("journeys", queryset=journeys)
    trip = Trip.objects.prefetch_related(prefetch).get(pk=trip_id)
    other_trips = (
        Trip.objects.filter(
            trip_type=Trip.TripType.AWAY,
            travel_date__range=(trip.travel_date - timedelta(days=1),
                                trip.travel_date + timedelta(days=1)),
        )
        .exclude(pk=trip_id)
        .order_by("pk")
        .prefetch_related(prefetch)
    )
    user_options = _distinct_options(trip)
    results: list[dict] = []

    for other_trip in other_trips:
        fan_options = _distinct_options(other_trip)
        stretches: dict[tuple, list[Leg]] = {}
        pending: list[list[Leg]] = []

        for _, user_legs, _ in user_options:
            for _, fan_legs, _ in fan_options:
                for pairs in _stretches(user_legs, fan_legs):
                    _add_stretch(stretches, pending, _representative(pairs))

        while pending:
            stretch = pending.pop()
            for other in list(stretches.values()):
                for pairs in _stretches(stretch, other):
                    _add_stretch(stretches, pending, _representative(pairs))

        for stretch in stretches.values():
            user_matches = [(journey, _matching_legs(legs, stretch))
                            for journey, legs, _ in user_options]
            legs = next((matched for _, matched in user_matches if matched is not None), None)
            if legs is None:
                continue
            options = [
                {
                    "journey": journey,
                    "includes_stretch": _matching_legs(fan_legs, stretch) is not None,
                }
                for journey, fan_legs, _ in fan_options
            ]
            journey_ids = [journey.pk for journey, matched in user_matches if matched is not None]
            included = sum(1 for option in options if option["includes_stretch"])
            if not included:
                continue
            results.append({"other_trip": other_trip, "legs": legs, "journey_ids": journey_ids,
                            "fan_options": options,
                            "coverage": {"included": included, "total": len(options)}})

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
