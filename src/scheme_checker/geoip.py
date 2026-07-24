"""Offline IP → approximate location, for the admin visitor log.

Privacy by design: lookups run entirely on our own server against a local
MaxMind GeoLite2 database file — **no visitor IP is ever sent to a third
party**. If the database file is absent (dev boxes, CI), every lookup simply
returns ``None`` and the admin UI shows "—" instead of a location.

Accuracy is coarse: country + region + city at best. Indian mobile-data IPs
(Jio/Airtel) frequently resolve only to the telecom's regional hub, so treat
the result as "roughly where", never a precise address.

Setup (one-time):
    1. Create a free MaxMind account: https://www.maxmind.com/en/geolite2/signup
    2. Download "GeoLite2 City" (the ``.mmdb`` file).
    3. Put it at ``data/GeoLite2-City.mmdb`` or point ``GEOIP_DB`` at it.
    4. ``pip install geoip2`` (already in requirements.txt).
"""

import ipaddress
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA_DIR = Path(__file__).parent.parent.parent / "data"
_DEFAULT_DB = _DATA_DIR / "GeoLite2-City.mmdb"

# Sentinel so we only try (and log) a failed reader load once per process.
_reader_loaded = False
_reader: Any | None = None


def _db_path() -> Path:
    return Path(os.environ.get("GEOIP_DB", _DEFAULT_DB))


def _get_reader() -> Any | None:
    """Load the MaxMind reader once; return None if lib or file is unavailable."""
    global _reader_loaded, _reader
    if _reader_loaded:
        return _reader
    _reader_loaded = True
    path = _db_path()
    if not path.exists():
        return None
    try:
        import geoip2.database  # imported only when a DB is actually present

        _reader = geoip2.database.Reader(str(path))
    except Exception:
        _reader = None
    return _reader


def _is_public(ip: str) -> bool:
    """Only public, routable IPs are worth looking up."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return not (addr.is_private or addr.is_loopback or addr.is_reserved or addr.is_link_local)


@lru_cache(maxsize=2048)
def lookup(ip: str | None) -> str | None:
    """Return a human string like ``"Ahmedabad, Gujarat, IN"`` or ``None``.

    Never raises — geolocation must not break the admin dashboard. Results are
    cached in-process so re-rendering the log doesn't repeat DB reads.
    """
    if not ip or not _is_public(ip):
        return None
    reader = _get_reader()
    if reader is None:
        return None
    try:
        r = reader.city(ip)
    except Exception:
        return None
    parts = [
        r.city.name,
        r.subdivisions.most_specific.name if r.subdivisions else None,
        r.country.iso_code,
    ]
    label = ", ".join(p for p in parts if p)
    return label or None


def available() -> bool:
    """True when a geo database is loaded (for admin UI hints)."""
    return _get_reader() is not None
