"""Spot a train that two Transitous feeds both list in one answer.

A foreign feed repeats some trains calling in Germany under its own stop ids, without
the train type and with slightly different times. Saving it would add duplicate
Stations and waste a result. The rule is deliberately narrow: it only drops a listing
from one answer, and never merges Stations.
"""
from datetime import datetime
from math import cos, hypot, radians
from typing import Optional

from transport.services.station_identity import has_german_station_id

MAX_TIME_DIFFERENCE_SECONDS = 120
# Feeds place the same platform within about 100 m; neighbouring stations are further.
MAX_DISTANCE_METRES = 150


def without_duplicate_trains(itineraries: list[dict]) -> list[dict]:
    """Drop itineraries that repeat another one's trains with fewer German station ids."""
    return [
        itinerary for itinerary in itineraries
        if not any(_is_better_listing(other, itinerary) for other in itineraries)
    ]


def _rides(itinerary: dict) -> list[dict]:
    """The itinerary's trains: consecutive Legs with one train number are one ride."""
    rides: list[dict] = []
    for leg in itinerary.get("legs", []):
        if leg.get("mode") == "WALK":
            continue
        train_type, _, number = (leg.get("tripShortName") or "").rpartition(" ")
        stops = [leg["from"], leg["to"]]
        ride = {
            "mode": leg.get("mode"),
            "type": train_type,
            "number": number,
            "from": leg["from"],
            "to": leg["to"],
            "start": leg.get("scheduledStartTime") or leg.get("startTime"),
            "end": leg.get("scheduledEndTime") or leg.get("endTime"),
            "stops": stops,
        }
        previous = rides[-1] if rides else None
        if previous and number and (previous["mode"], previous["number"]) == (ride["mode"], number):
            previous.update(to=ride["to"], end=ride["end"], stops=previous["stops"] + stops)
            previous["type"] = previous["type"] or train_type
        else:
            rides.append(ride)
    return rides


def _german_share(rides: list[dict]) -> float:
    """How many of the stops carry a German station number."""
    stops = [stop for ride in rides for stop in ride["stops"]]
    german = sum(
        has_german_station_id(stop.get("stopId", ""), stop.get("parentId")) for stop in stops
    )
    return german / len(stops) if stops else 0


def _is_better_listing(better: dict, worse: dict) -> bool:
    first, second = _rides(better), _rides(worse)
    return (
        len(first) == len(second)
        and all(map(_same_train, first, second))
        and _german_share(first) > _german_share(second)
    )


def _same_train(first: dict, second: dict) -> bool:
    return (
        first["mode"] == second["mode"]
        and first["number"] != ""
        and first["number"] == second["number"]
        and (first["type"] == second["type"] or not first["type"] or not second["type"])
        and all(_same_time(first[key], second[key]) for key in ("start", "end"))
        and all(_same_place(first[key], second[key]) for key in ("from", "to"))
    )


def _same_time(first: Optional[str], second: Optional[str]) -> bool:
    if not (first and second):
        return False
    difference = datetime.fromisoformat(first) - datetime.fromisoformat(second)
    return abs(difference.total_seconds()) <= MAX_TIME_DIFFERENCE_SECONDS


def _same_place(first: dict, second: dict) -> bool:
    if not all(key in place for place in (first, second) for key in ("lat", "lon")):
        return False
    north = (first["lat"] - second["lat"]) * 111_000
    east = (first["lon"] - second["lon"]) * 111_000 * cos(radians(first["lat"]))
    return hypot(north, east) <= MAX_DISTANCE_METRES
