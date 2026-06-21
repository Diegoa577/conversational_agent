import time

import pytest
from fastapi import Depends, FastAPI, Request
from starlette.testclient import TestClient

from src.api.rate_limiter import RateLimiter, get_rate_limiter


class TestRateLimiter:
    def _make_request(self, ip: str = "127.0.0.1") -> Request:
        return Request({"type": "http", "client": (ip, 12345), "headers": []})

    def test_allows_requests_under_limit(self):
        limiter = RateLimiter(max_requests=3, window_seconds=60)
        request = self._make_request()
        assert limiter(request) is None
        assert limiter(request) is None
        assert limiter(request) is None

    def test_blocks_requests_over_limit(self):
        limiter = RateLimiter(max_requests=2, window_seconds=60)
        request = self._make_request()
        limiter(request)
        limiter(request)
        with pytest.raises(Exception) as exc_info:
            limiter(request)
        assert exc_info.value.status_code == 429

    def test_separate_buckets_per_ip(self):
        limiter = RateLimiter(max_requests=1, window_seconds=60)
        req_a = self._make_request("10.0.0.1")
        req_b = self._make_request("10.0.0.2")
        assert limiter(req_a) is None
        assert limiter(req_b) is None

    def test_window_resets_after_time(self):
        limiter = RateLimiter(max_requests=1, window_seconds=0)
        request = self._make_request()
        limiter(request)
        time.sleep(0.01)
        assert limiter(request) is None


class TestRateLimiterIntegration:
    def test_endpoint_dependency_blocks_excess_requests(self):
        app = FastAPI()

        @app.get("/limited", dependencies=[Depends(get_rate_limiter(max_requests=2, window_seconds=60))])
        def limited():
            return {"ok": True}

        client = TestClient(app)
        assert client.get("/limited").status_code == 200
        assert client.get("/limited").status_code == 200
        response = client.get("/limited")
        assert response.status_code == 429
        assert "Rate limit exceeded" in response.json()["detail"]
