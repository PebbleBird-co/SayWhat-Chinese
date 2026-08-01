import asyncio
import math
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request

from app.core.exceptions import APIError


class InMemoryRateLimiter:
    def __init__(
        self,
        *,
        requests: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.requests = requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._requests_by_key: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, key: str) -> int | None:
        now = self._clock()
        cutoff = now - self.window_seconds
        async with self._lock:
            bucket = self._requests_by_key[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.requests:
                return max(1, math.ceil(self.window_seconds - (now - bucket[0])))
            bucket.append(now)
            return None


async def enforce_rate_limit(request: Request) -> None:
    limiter: InMemoryRateLimiter = request.app.state.rate_limiter
    client_ip = request.client.host if request.client is not None else "unknown"
    retry_after = await limiter.check(client_ip)
    if retry_after is not None:
        raise APIError(
            status_code=429,
            code="RATE_LIMITED",
            message=f"Rate limit exceeded. Retry in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )
