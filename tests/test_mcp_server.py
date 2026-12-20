"""Unit tests for a-share-mcp server contracts and dynamic date resolution."""

from __future__ import annotations

import asyncio
from datetime import datetime
from unittest.mock import MagicMock

import pandas as pd
import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

import mcp_server
from src.use_cases import date_utils as uc_date


class _FakeClock:
    """Controllable datetime substitute for testing dynamic date evaluation."""

    def __init__(self, current: datetime) -> None:
        self.current = current

    def __call__(self, *args: int, **kwargs: int) -> datetime:
        return datetime(*args, **kwargs)

    def now(self) -> datetime:
        return self.current

    def strptime(self, date_string: str, fmt: str) -> datetime:
        return datetime.strptime(date_string, fmt)


class _StubDataSource:
    """Minimal stub implementing get_trade_dates for date_utils tests."""

    def __init__(self, rows: list[tuple[str, str]]) -> None:
        self._rows = rows
        self.calls: list[tuple[str, str]] = []

    def get_trade_dates(self, start_date: str | None = None, end_date: str | None = None) -> pd.DataFrame:
        self.calls.append((start_date or "", end_date or ""))
        return pd.DataFrame(self._rows, columns=["calendar_date", "is_trading_day"])


def test_current_date_is_evaluated_dynamically_not_frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    assert not hasattr(mcp_server, "current_date"), "module-level frozen current_date must not exist"

    clock = _FakeClock(datetime(2026, 7, 1, 23, 59))
    monkeypatch.setattr(mcp_server, "datetime", clock)
    assert mcp_server.get_current_date() == "2026-07-01"

    clock.current = datetime(2026, 7, 2, 0, 1)
    assert mcp_server.get_current_date() == "2026-07-02"


def test_mcp_app_registers_core_tools_and_dynamic_date_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    stub_ds = MagicMock()
    app = mcp_server.create_app(stub_ds)

    tools = asyncio.run(app.list_tools())
    tool_names = {tool.name for tool in tools}
    expected = {
        "get_current_date",
        "get_latest_trading_date",
        "get_market_analysis_timeframe",
        "is_trading_day",
        "get_historical_k_data",
    }
    assert expected.issubset(tool_names)

    clock = _FakeClock(datetime(2026, 12, 20, 9, 30))
    monkeypatch.setattr(mcp_server, "datetime", clock)
    result = asyncio.run(app.call_tool("get_current_date", {}))
    assert "2026-12-20" in str(result)

    clock.current = datetime(2026, 12, 21, 9, 30)
    result_next = asyncio.run(app.call_tool("get_current_date", {}))
    assert "2026-12-21" in str(result_next)


def test_build_streamable_http_app_uses_direct_method_and_bearer_auth() -> None:
    app = mcp_server.create_app(MagicMock())
    http_app = mcp_server._build_streamable_http_app(app, bearer_token="test-secret")
    assert isinstance(http_app, Starlette)

    # Verify BearerAuthMiddleware directly on a minimal Starlette route
    protected = Starlette(routes=[Route("/health", lambda _req: PlainTextResponse("ok"))])
    protected.add_middleware(mcp_server.BearerAuthMiddleware, token="expected-token")
    client = TestClient(protected)

    assert client.get("/health").status_code == 401
    assert client.get("/health", headers={"Authorization": "Bearer wrong"}).status_code == 401
    resp = client.get("/health", headers={"Authorization": "Bearer expected-token"})
    assert resp.status_code == 200
    assert resp.text == "ok"


def test_date_utils_latest_trading_date_and_timeframe(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = _FakeClock(datetime(2026, 5, 18, 10, 0))
    monkeypatch.setattr(uc_date, "datetime", clock)

    ds = _StubDataSource(
        [
            ("2026-05-15", "1"),
            ("2026-05-16", "0"),
            ("2026-05-17", "0"),
            ("2026-05-18", "1"),
            ("2026-05-19", "1"),
        ]
    )
    assert uc_date.get_latest_trading_date(ds) == "2026-05-18"
    assert uc_date.get_market_analysis_timeframe("recent") == "2026-05-01 至 2026-05-18"
    assert uc_date.get_market_analysis_timeframe("quarter") == "2026-04-01 至 2026-05-18"

    with pytest.raises(ValueError, match="Invalid period"):
        uc_date.get_market_analysis_timeframe("invalid")
