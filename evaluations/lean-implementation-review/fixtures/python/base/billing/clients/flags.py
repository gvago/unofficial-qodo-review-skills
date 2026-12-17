import os

from billing.clients.http import get_json

BASE = os.environ.get("FLAGS_URL", "http://flags.internal")


def is_enabled(flag: str, company_id: str) -> bool:
    """One HTTP round-trip to the flag service per call."""
    return bool(get_json("flags", f"{BASE}/flags/{flag}?company={company_id}")["enabled"])


def get_flags(flags: list[str], company_id: str) -> dict[str, bool]:
    """Several flags for one company in a single round-trip; unknown flags are absent."""
    return get_json("flags", f"{BASE}/flags?names={','.join(flags)}&company={company_id}")
