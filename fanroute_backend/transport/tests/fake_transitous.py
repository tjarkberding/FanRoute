"""Offline stand-in for the Transitous HTTP API, built from trimmed real responses.

As with the real API, a station's geocode id differs from the stop ids that /v6/plan
reports in its Legs, because the Legs come from whichever feed supplies the train.
"""
from unittest.mock import MagicMock


def geocode_match(match_id, name, area, importance, country="DE"):
    return {
        "type": "STOP",
        "id": match_id,
        "name": name,
        "country": country,
        "importance": importance,
        "areas": [
            {"name": "Deutschland", "adminLevel": 2.0, "default": False},
            {"name": area, "adminLevel": 6.0, "default": True},
        ],
    }


AT_FEED = "at-Railway-Current-Reference-Data-2026_"

FRANKFURT_HBF = geocode_match(
    AT_FEED + "de:06412:10:16:16", "Frankfurt (M) Hbf", "Frankfurt am Main", 3.7e-5
)
MUNICH_HBF = geocode_match(AT_FEED + "de:09162:100:1:1", "München Hbf", "München", 4.9e-5)

# The API ranks by text score, so the main station is not necessarily first.
GEOCODE = {
    "Frankfurt am Main": [
        geocode_match(
            "de-DELFI_de:06412:2899", "Frankfurt am Main - Stadion", "Frankfurt am Main", 2.7e-6
        ),
        FRANKFURT_HBF,
    ],
    "München": [MUNICH_HBF],
}


def place(stop_id, name, parent_id=None):
    data = {"stopId": stop_id, "name": name}
    if parent_id:
        data["parentId"] = parent_id
    return data


FRANKFURT_PLATFORM = place("de-DELFI_de:06412:10:1:1", "Frankfurt (Main) Hauptbahnhof")
FRANKFURT_TIEF = place("de-DELFI_de:06412:7010", "Frankfurt (Main) Hauptbahnhof tief")
MUNICH_PLATFORM = place(
    "de-DELFI_de:09162:100:22:23", "München Hbf", parent_id="de-DELFI_de:09162:100"
)


def leg(origin, destination, start, end, train="ICE 1107", mode="HIGHSPEED_RAIL"):
    return {
        "mode": mode,
        "tripShortName": train,
        "from": origin,
        "to": destination,
        "startTime": start,
        "endTime": end,
        "intermediateStops": [],
    }


def itinerary(start="2026-03-15T15:00:00Z", end="2026-03-15T19:00:00Z", origin=None,
              destination=None, train="ICE 1107"):
    return {"legs": [leg(
        origin or FRANKFURT_PLATFORM, destination or MUNICH_PLATFORM, start, end, train
    )]}


class FakeTransitous:
    """Use as the side_effect of a patched requests.get."""

    def __init__(self, itineraries=(), geocode=None):
        self.itineraries = list(itineraries)
        self.geocode = GEOCODE if geocode is None else geocode
        self.requests = []

    def __call__(self, url, params=None, **kwargs):
        self.requests.append((url, params))
        response = MagicMock()
        if url.endswith("/v1/geocode"):
            response.json.return_value = self.geocode.get(params["text"], [])
        else:
            itineraries = self.itineraries[:params["numItineraries"]]
            response.json.return_value = {"itineraries": itineraries}
        return response

    def params_for(self, path: str) -> list[dict]:
        return [params for url, params in self.requests if url.endswith(path)]
