"""Hands out each split's seeds from the frozen contracts, and keeps the test split locked until D9."""
import os

from contracts.config import load

OPEN_TEST_ENV = "MRO_OPEN_TEST_SPLIT"


class LockedSplitError(Exception):
    """Raised when something asks for test split seeds without the flag only the D9 script sets."""


def split_seeds(name: str) -> range:
    """The seeds for one split, both ends included. The test split refuses unless MRO_OPEN_TEST_SPLIT is "1"."""
    low, high = load()["splits"][name]
    if name == "test":
        require_test_unlocked()
    return range(low, high + 1)


def require_test_unlocked() -> None:
    """Raises LockedSplitError unless MRO_OPEN_TEST_SPLIT is "1", which only the two D9 scripts set."""
    if os.environ.get(OPEN_TEST_ENV) != "1":
        raise LockedSplitError(
            f"The test split is opened once, on D9. Set {OPEN_TEST_ENV}=1 only in the D9 script."
        )
