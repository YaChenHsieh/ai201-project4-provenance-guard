"""
Shared SlowAPI limiter instance.

Imported by main.py (for middleware registration) and by each router
that needs to apply a rate-limit decorator.  Keeping it in one place
prevents multiple Limiter objects from being created, which would cause
limits from different routers to be tracked separately.

key_func=get_remote_address limits per client IP address.
Default storage is in-process memory, which is correct for a
single-worker development server.  Replace with a Redis backend
(storage_uri="redis://...") for multi-worker production deployments.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
