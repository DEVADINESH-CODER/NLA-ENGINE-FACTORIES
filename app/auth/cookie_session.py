from __future__ import annotations

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer


def create_session_token(user_id: int, secret: str) -> str:
    ser = URLSafeTimedSerializer(secret)
    return ser.dumps({"u": user_id})


def parse_session_token(token: str, secret: str, max_age_seconds: int) -> int | None:
    ser = URLSafeTimedSerializer(secret)
    try:
        data = ser.loads(token, max_age=max_age_seconds)
        return int(data["u"])
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        return None
