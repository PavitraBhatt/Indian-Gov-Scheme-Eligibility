"""Offline IP geolocation: must degrade gracefully and never raise.

CI has no MaxMind DB file, so these assert the no-DB behaviour (returns None
for everything) plus the input-validation that runs before any DB read.
"""

from scheme_checker import geoip


def test_lookup_never_raises_and_handles_bad_input():
    for bad in (None, "", "—", "not-an-ip", "999.999.999.999"):
        assert geoip.lookup(bad) is None


def test_private_and_reserved_ips_are_skipped():
    for ip in ("192.168.1.1", "10.0.0.5", "127.0.0.1", "::1", "169.254.0.1"):
        assert geoip.lookup(ip) is None


def test_public_ip_returns_none_without_db():
    # Real public IP, but no DB installed in CI -> None, not an error.
    assert geoip.available() is False
    assert geoip.lookup("49.43.243.35") is None


def test_recent_visitors_include_location_key():
    from scheme_checker.analytics import recent_visitors

    for v in recent_visitors(limit=5):
        assert "location" in v
