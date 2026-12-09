import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pytest_configure(config):
    config.addinivalue_line("markers", "live: calls the real Gemini model (run with --live)")


def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", default=False, help="run live model tests")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--live"):
        return
    skip = pytest.mark.skip(reason="live model test; pass --live")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def _fresh_guard():
    """The limiters and the breaker are process-wide; every test starts with them empty."""
    from app import guard
    guard.reset()
    yield
    guard.reset()
