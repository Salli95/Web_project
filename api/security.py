"""Passwords, tokens, login rate limiting, and security logging: no HTTP."""

from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import json
import sys
from threading import Lock
import time

import jwt
from pwdlib import PasswordHash

from config import settings

ALGORITHM = "HS256"
ISSUER = "course-catalog-api"

password_hash = PasswordHash.recommended()  # Argon2id
DUMMY_HASH = password_hash.hash("not-a-real-password")


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)


def read_access_token(token: str) -> int:
    """Returns the user id or raises jwt.InvalidTokenError."""
    claims = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        options={"require": ["exp", "sub", "iss"]},
    )
    try:
        return int(claims["sub"])
    except ValueError:
        raise jwt.InvalidTokenError("sub is not a user id") from None


class LoginRateLimiter:
    """In-memory sliding-window limiter for failed login attempts per email (SEC-03).

    Single-instance design documented in docs/ARCHITECTURE.md.
    """

    def __init__(self, max_attempts: int = 5, window_seconds: int = 15 * 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        bucket = self._attempts[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if not bucket:
            self._attempts.pop(key, None)
        return bucket

    def check(self, key: str) -> tuple[bool, int]:
        """Returns (is_allowed, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, now)
            if len(bucket) >= self.max_attempts:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after
            return True, 0

    def record_failure(self, key: str) -> tuple[bool, int]:
        """Records a failed attempt and returns (is_now_blocked, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, now)
            bucket.append(now)
            self._attempts[key] = bucket
            if len(bucket) >= self.max_attempts:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return True, retry_after
            return False, 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)


login_limiter = LoginRateLimiter(max_attempts=5, window_seconds=15 * 60)


def log_security_event(
    status: int,
    event: str,
    *,
    email: str | None = None,
    user_id: int | None = None,
    path: str | None = None,
) -> None:
    """Write structured security events to stdout without secrets (SEC-12)."""
    entry: dict[str, object] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": "warning",
        "event": event,
        "status": status,
    }
    if email is not None:
        entry["email"] = email
    if user_id is not None:
        entry["userId"] = user_id
    if path is not None:
        entry["path"] = path
    print(json.dumps(entry, ensure_ascii=False), file=sys.stdout, flush=True)
