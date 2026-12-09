"""Spot a train that two Transitous feeds both list in one answer.

A foreign feed repeats some trains calling in Germany under its own stop ids, without
the train type and with slightly different times. Saving it would add duplicate
Stations and waste a result. The rule is deliberately narrow: it only drops a listing
from one answer, and never merges Stations.
"""
from datetime import datetime
from math import cos, hypot, radians

from transport.services.station_identity import has_german_station_id

MAX_TIME_DIFFERENCE_SECONDS = 120
# Feeds place the same platform within about 100 m; neighbouring stations are further.
MAX_DISTANCE_METRES = 150


def without_duplicate_trains(itineraries: list[dict]) -> list[dict]:
    """Drop itineraries that repeat another one with fewer German station numbers."""
    return [
        itinerary for itinerary in itineraries
        if not any(_is_better_listing(other, itinerary) for other in itineraries)
    ]


def _transit_legs(itinerary: dict) -> list[dict]:
    return [leg for leg in itinerary.get("legs", []) if leg.get("mode") != "WALK"]


def _german_stops(legs: list[dict]) -> int:
    return sum(
        has_german_station_id(leg[end].get("stopId", ""), leg[end].get("parentId"))
        for leg in legs
        for end in ("from", "to")
    )


def _is_better_listing(better: dict, worse: dict) -> bool:
    first, second = _transit_legs(better), _transit_legs(worse)
    return (
        len(first) == len(second)
        and all(map(_same_train, first, second))
        and _german_stops(first) > _german_stops(second)
    )


def _same_train(first: dict, second: dict) -> bool:
    first_type, _, first_number = (first.get("tripShortName") or "").rpartition(" ")
    second_type, _, second_number = (second.get("tripShortName") or "").rpartition(" ")
    return (
        first.get("mode") == second.get("mode")
        and first_number != ""
        and first_number == second_number
        and (first_type == second_type or not first_type or not second_type)
        and all(_same_time(first, second, key) for key in ("StartTime", "EndTime"))
        and all(_same_place(first[end], second[end]) for end in ("from", "to"))
    )


def _same_time(first: dict, second: dict, key: str) -> bool:
    times = [leg.get(f"scheduled{key}") or leg.get(key[0].lower() + key[1:])
             for leg in (first, second)]
    if not all(times):
        return False
    first_time, second_time = map(datetime.fromisoformat, times)
    return abs((first_time - second_time).total_seconds()) <= MAX_TIME_DIFFERENCE_SECONDS


def _same_place(first: dict, second: dict) -> bool:
    if not all(key in place for place in (first, second) for key in ("lat", "lon")):
        return False
    north = (first["lat"] - second["lat"]) * 111_000
    east = (first["lon"] - second["lon"]) * 111_000 * cos(radians(first["lat"]))
    return hypot(north, east) <= MAX_DISTANCE_METRES
