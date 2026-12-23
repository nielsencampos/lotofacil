"""Fixtures shared by the tests of the two HTTP clients (Caixa and BrasilAPI)."""

from __future__ import annotations

import httpx
import pytest


class FakeHTTP:
    """Answers every httpx request from `routes` (URL -> response, or exception to raise) and
    keeps the requests it got. A URL with no route fails the test."""

    def __init__(self) -> None:
        self.routes: dict[str, httpx.Response | Exception] = {}
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.routes.get(str(request.url))
        if answer is None:
            pytest.fail(f"unexpected request: {request.method} {request.url}")
        if isinstance(answer, Exception):
            raise answer
        return answer

    @property
    def urls(self) -> list[str]:
        return [str(request.url) for request in self.requests]


@pytest.fixture
def http(monkeypatch) -> FakeHTTP:
    """httpx with its network layer replaced: httpx.get, the redirects and the timeouts are the
    real ones, and nothing can reach the network."""
    fake = FakeHTTP()
    transport = httpx.MockTransport(fake)
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: transport.handle_request(request)
    )
    return fake
