import time
from dataclasses import dataclass, field
from typing import Callable

from fastapi import HTTPException, Request, status

from src.api.i18n_helpers import get_request_language
from src.utils.i18n import translate_rate_limit_exceeded


@dataclass
class _RateLimitBucket:
    max_requests: int
    window_seconds: int
    requests: list[float] = field(default_factory=list)

    def is_allowed(self) -> tuple[bool, int, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        # Drop stale timestamps.
        self.requests = [ts for ts in self.requests if ts > cutoff]
        allowed = len(self.requests) < self.max_requests
        if allowed:
            self.requests.append(now)
        remaining = max(0, self.max_requests - len(self.requests))
        reset_at = int(time.time()) + (
            max(1, int(self.window_seconds - (now - self.requests[0])))
            if self.requests
            else self.window_seconds
        )
        return allowed, remaining, reset_at


class RateLimiter:
    """Fixed-window in-memory rate limiter keyed by client IP."""

    def __init__(
        self,
        max_requests: int = 60,
        window_seconds: int = 60,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, _RateLimitBucket] = {}

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def __call__(self, request: Request) -> None:
        ip = self._get_client_ip(request)
        bucket = self._buckets.setdefault(
            ip,
            _RateLimitBucket(
                max_requests=self.max_requests,
                window_seconds=self.window_seconds,
            ),
        )
        allowed, remaining, reset_at = bucket.is_allowed()
        if not allowed:
            retry_after = max(1, reset_at - int(time.time()))
            language = get_request_language(request)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=translate_rate_limit_exceeded(language),
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(self.max_requests),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(reset_at),
                },
            )
        request.state.rate_limit_remaining = remaining
        request.state.rate_limit_reset = reset_at


def get_rate_limiter(
    max_requests: int = 60,
    window_seconds: int = 60,
) -> Callable[[Request], None]:
    """Return a configured rate limiter dependency."""
    limiter = RateLimiter(max_requests=max_requests, window_seconds=window_seconds)
    return limiter
