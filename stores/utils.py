from __future__ import annotations

import math
import re
from datetime import datetime, time

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from geopy.distance import great_circle
from geopy.geocoders import Nominatim

from .constants import HOURS_FIELDS, SERVICE_CODES

HOURS_RE = re.compile(r"^([0-2]\d):([0-5]\d)-([0-2]\d):([0-5]\d)$")
STORE_ID_RE = re.compile(r"^S\d{4}$")
PHONE_RE = re.compile(r"^\d{3}-\d{3}-\d{4}$")
POSTAL_RE = re.compile(r"^\d{5}$")
STATE_RE = re.compile(r"^[A-Za-z]{2}$")
COUNTRY_RE = re.compile(r"^[A-Za-z]{3}$")


class ValidationError(ValueError):
    pass


def get_client_ip(request) -> str:
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def validate_lat_lon(lat: float, lon: float) -> None:
    if lat < -90 or lat > 90:
        raise ValidationError("Latitude out of range.")
    if lon < -180 or lon > 180:
        raise ValidationError("Longitude out of range.")


def validate_store_id(value: str) -> None:
    if not STORE_ID_RE.match(value):
        raise ValidationError("store_id must be in format S0001.")


def validate_phone(value: str) -> None:
    if not PHONE_RE.match(value):
        raise ValidationError("Phone must be in format XXX-XXX-XXXX.")


def validate_postal_code(value: str) -> None:
    if not POSTAL_RE.match(value):
        raise ValidationError("Postal code must be 5 digits.")


def normalize_state(value: str) -> str:
    if not value:
        raise ValidationError("State code is required.")
    value = value.strip().upper()
    if not STATE_RE.match(value):
        raise ValidationError("State code must be 2 letters.")
    return value


def normalize_country(value: str) -> str:
    if not value:
        raise ValidationError("Country code is required.")
    value = value.strip().upper()
    if not COUNTRY_RE.match(value):
        raise ValidationError("Country code must be 3 letters.")
    return value


def _parse_time_component(hour_str: str, minute_str: str, allow_midnight: bool) -> time:
    hour = int(hour_str)
    minute = int(minute_str)
    if hour == 24 and minute == 0 and allow_midnight:
        return time(23, 59, 59)
    if hour >= 24 or minute >= 60:
        raise ValidationError("Hours must be between 00:00 and 24:00.")
    return time(hour, minute)


def validate_hours_value(value: str) -> str:
    if value == "closed":
        return value
    match = HOURS_RE.match(value)
    if not match:
        raise ValidationError("Hours must be HH:MM-HH:MM or 'closed'.")
    start_h, start_m, end_h, end_m = match.groups()
    start = _parse_time_component(start_h, start_m, allow_midnight=False)
    end = _parse_time_component(end_h, end_m, allow_midnight=True)
    if start >= end:
        raise ValidationError("Hours start must be before end.")
    return value


def parse_hours(value: str) -> tuple[time | None, time | None]:
    if value == "closed":
        return None, None
    match = HOURS_RE.match(value)
    if not match:
        raise ValidationError("Hours must be HH:MM-HH:MM or 'closed'.")
    start_h, start_m, end_h, end_m = match.groups()
    start = _parse_time_component(start_h, start_m, allow_midnight=False)
    end = _parse_time_component(end_h, end_m, allow_midnight=True)
    return start, end


def is_open_now(store, now: datetime | None = None) -> bool:
    if now is None:
        now = timezone.localtime()
    weekday = now.weekday()
    field = HOURS_FIELDS[weekday]
    hours_value = getattr(store, field)
    start, end = parse_hours(hours_value)
    if not start or not end:
        return False
    return start <= now.time() <= end


def normalize_services(services_value) -> list[str]:
    if not services_value:
        return []
    if isinstance(services_value, str):
        services = [s for s in services_value.split("|") if s]
    else:
        services = list(services_value)
    normalized = [str(value).strip() for value in services if str(value).strip()]
    invalid = [value for value in normalized if value not in SERVICE_CODES]
    if invalid:
        raise ValidationError(f"Invalid services: {', '.join(invalid)}")
    return normalized


def calculate_bounding_box(lat: float, lon: float, radius_miles: float) -> tuple[float, float, float, float]:
    lat_delta = radius_miles / 69.0
    lat_rad = math.radians(lat)
    lon_delta = radius_miles / (69.0 * max(math.cos(lat_rad), 0.0001))
    min_lat = lat - lat_delta
    max_lat = lat + lat_delta
    min_lon = lon - lon_delta
    max_lon = lon + lon_delta
    return min_lat, max_lat, min_lon, max_lon


def geocode_query(query: str) -> dict | None:
    cache_key = f"geocode:{query.lower()}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    geolocator = Nominatim(user_agent="store-locator", timeout=10)
    try:
        location = geolocator.geocode(query)
    except Exception:
        return None
    if not location:
        return None
    coords = {"lat": location.latitude, "lon": location.longitude}
    cache.set(cache_key, coords, timeout=settings.GEOCODE_CACHE_TTL)
    return coords


def distance_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return great_circle((lat1, lon1), (lat2, lon2)).miles
