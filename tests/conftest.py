"""
Session-wide test configuration.

Rate limiting: SlowAPI tracks request counts in MemoryStorage keyed by IP.
All TestClient requests share the same IP ("testclient"), so tests that
fire many requests to the same endpoint will hit the production limit and
return 429 unexpectedly.

Resetting storage before each test gives every test a clean counter.
Tests that specifically want to verify 429 behaviour (test_rate_limits.py)
are not exempt — they fire exactly enough requests to cross the limit
within a single test, so the reset at the start of that test is sufficient.
"""

import pytest

from app.services.limiter import limiter


@pytest.fixture(autouse=True)
def reset_rate_limit_storage():
    limiter._storage.reset()
    yield
