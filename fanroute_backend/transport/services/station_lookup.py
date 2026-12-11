"""Which of the geocoder's matches a search term means. No HTTP, no ORM."""
import re
from typing import Optional

# English names, and "Frankfurt", which would otherwise also allow Frankfurt (Oder).
CITY_ALIASES = {
    "cologne": "Köln",
    "frankfurt": "Frankfurt am Main",
    "hanover": "Hannover",
    "munich": "München",
    "nuremberg": "Nürnberg",
}
UMLAUTS = {"ae": "ä", "oe": "ö", "ue": "ü"}


def city_query(name: str) -> str:
    """The text to geocode for what the user typed."""
    city = re.sub(r"\s+(hbf|hauptbahnhof)$", "", name.strip(), flags=re.IGNORECASE)
    return CITY_ALIASES.get(city.casefold(), city)


def with_umlauts(query: str) -> str:
    """Read "ae", "oe" and "ue" as umlauts, for a query typed without them."""
    return re.sub(
        "ae|oe|ue",
        lambda m: UMLAUTS[m[0].lower()].upper() if m[0][0].isupper() else UMLAUTS[m[0].lower()],
        query,
        flags=re.IGNORECASE,
    )


def _fold(text: str) -> str:
    """Make spellings comparable: case, umlauts and hyphens."""
    text = text.casefold()
    for ascii_spelling, umlaut in UMLAUTS.items():
        text = text.replace(umlaut, ascii_spelling)
    return " ".join(text.replace("-", " ").split())


def _default_area(match: dict) -> str:
    return next((area["name"] for area in match.get("areas", []) if area.get("default")), "")


def _is_in_city(match: dict, city: str) -> bool:
    area = _fold(_default_area(match))
    city = _fold(city)
    # The prefix covers official names such as "Freiburg im Breisgau".
    return area == city or area.startswith(f"{city} ")


def best_match(matches: list[dict], query: str) -> Optional[dict]:
    """The main station of the German city `query`, else the German station of that name."""
    german = [m for m in matches if m.get("country") == "DE"]
    candidates = (
        [m for m in german if _is_in_city(m, query)]
        or [m for m in german if _fold(m.get("name", "")) == _fold(query)]
    )
    return max(candidates, key=lambda m: m.get("importance", 0), default=None)
