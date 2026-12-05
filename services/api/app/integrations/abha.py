"""ABHA lookups behind one small interface, so the source of records can change later.

Today the only provider is SimulatedAbha: four synthetic demo records and no connection
to ABDM. A real provider (for example the ABDM sandbox's ABHA verification) would be a new
class with the same `lookup()` method; the router wouldn't need to change.

Rules every provider must keep (the router checks consent before calling any of them):
- Only look up a number after the person has agreed.
- Never store the ABHA number itself: keep at most the keyed hash from `abha_key()`.
"""

from typing import Protocol

from app.mock_data import ABHA_DEMO, abha_key
from app.schemas import AbhaRecord


class AbhaProvider(Protocol):
    """Anything that can turn an ABHA number into a medical-history record."""

    name: str

    def lookup(self, abha_number: str) -> AbhaRecord | None:
        """The record for this number, or None if there isn't one."""
        ...


class SimulatedAbha:
    """Synthetic records only (see ABHA_DEMO in mock_data.py). Nothing leaves the server."""

    name = "simulated"

    def lookup(self, abha_number: str) -> AbhaRecord | None:
        # The demo records are keyed by the hash, so the number is never kept in memory either.
        return ABHA_DEMO.get(abha_key(abha_number))


def abha_provider() -> AbhaProvider:
    """The provider the server uses. Always the simulated one in this prototype."""
    return SimulatedAbha()
