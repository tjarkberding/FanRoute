"""The one rule for when two Transitous stop ids mean the same station."""
import re
from typing import Optional

# German station number (DHID/IFOPT), which most feeds embed in their stop ids.
GERMAN_STATION_ID = re.compile(r"de:\d{5}:\d+")


def station_key(stop_id: str, parent_id: Optional[str] = None) -> str:
    """Normalise a stop to its station, ignoring feed prefixes and platform suffixes."""
    raw = parent_id or stop_id
    match = GERMAN_STATION_ID.search(raw)
    return match.group(0) if match else raw


def has_german_station_id(stop_id: str, parent_id: Optional[str] = None) -> bool:
    return bool(GERMAN_STATION_ID.search(parent_id or stop_id))
