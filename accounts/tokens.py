from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

import jwt
from django.conf import settings


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(user) -> str:
    now = _utc_now()
    payload = {
        "user_id": user.pk,
        "email": user.email,
        "role": user.role.name if user.role else None,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + settings.JWT_ACCESS_TTL).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def create_refresh_token(user) -> str:
    now = _utc_now()
    payload = {
        "user_id": user.pk,
        "email": user.email,
        "role": user.role.name if user.role else None,
        "type": "refresh",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + settings.JWT_REFRESH_TTL).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
