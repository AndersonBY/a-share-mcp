# a-share-mcp Agent Map

MCP server exposing China A-share market data, financial statements, macroeconomic indicators, and trading-calendar utilities backed by Baostock.

## Repository Layout
- `mcp_server.py`: FastMCP server entrypoint (`create_app`, `main`, `BearerAuthMiddleware`, stdio/sse/streamable-http transports).
- `src/data_source_interface.py`: Abstract `FinancialDataSource` contract.
- `src/baostock_data_source.py`: Concrete Baostock adapter.
- `src/tools/`: MCP tool registration modules (`stock_market`, `financial_reports`, `indices`, `market_overview`, `macroeconomic`, `date_utils`, `analysis`, `helpers`).
- `src/use_cases/`: Domain use-case functions called by tools.
- `src/services/tool_runner.py`: Shared tool execution/error wrapper.
- `src/formatting/markdown_formatter.py`: Tabular markdown formatting helpers.
- `tests/`: Pytest unit tests for server contracts and date utilities.

## Engineering Rules
- Evaluate current dates dynamically per request (`get_current_date()` / `datetime.now()` inside tool calls) — never freeze dates at module import time.
- Keep `FinancialDataSource` decoupled from Baostock so tools and use cases remain testable with fake data sources.
- Call FastMCP APIs directly (`fastmcp_app.streamable_http_app()`) without `getattr` compatibility shims.
- Never hardcode or commit credentials; HTTP auth reads `A_SHARE_BEARER_TOKEN` from environment variables.

## Commands
- Run server (stdio): `uv run a-share-mcp`
- Run Streamable HTTP: `uv run a-share-mcp --transport streamable-http --host 127.0.0.1 --port 8000`
- Run tests: `uv run pytest`
- Lint & typecheck: `uv run ruff check .` / `uv run pyright`
