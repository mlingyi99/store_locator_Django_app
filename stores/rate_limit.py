from django.conf import settings
from django.core.cache import cache


class RateLimitResult:
    def __init__(self, allowed: bool, headers: dict):
        self.allowed = allowed
        self.headers = headers


def _increment(key: str, window_seconds: int) -> int:
    if cache.add(key, 1, window_seconds):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, window_seconds)
        return 1


def check_search_rate_limit(client_ip: str) -> RateLimitResult:
    per_minute = settings.RATE_LIMITS["SEARCH_PER_MINUTE"]
    per_hour = settings.RATE_LIMITS["SEARCH_PER_HOUR"]
    minute_key = f"rate:search:minute:{client_ip}"
    hour_key = f"rate:search:hour:{client_ip}"

    minute_count = _increment(minute_key, 60)
    hour_count = _increment(hour_key, 60 * 60)

    remaining_minute = max(0, per_minute - minute_count)
    remaining_hour = max(0, per_hour - hour_count)

    allowed = minute_count <= per_minute and hour_count <= per_hour
    headers = {
        "X-RateLimit-Limit-Minute": str(per_minute),
        "X-RateLimit-Remaining-Minute": str(remaining_minute),
        "X-RateLimit-Limit-Hour": str(per_hour),
        "X-RateLimit-Remaining-Hour": str(remaining_hour),
    }
    if not allowed:
        headers["Retry-After"] = "60"
    return RateLimitResult(allowed=allowed, headers=headers)
