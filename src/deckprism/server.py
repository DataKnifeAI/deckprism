"""MCP server. Tools: list/balances/transactions/health only."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from deckprism.tools import (
    TOOL_NAMES,
    ToolError,
    get_balances,
    get_transactions,
    healthcheck,
    list_accounts,
)


def build_mcp(**kwargs) -> FastMCP:
    mcp = FastMCP("deckprism", **kwargs)
    register_tools(mcp)
    return mcp


def register_tools(mcp: FastMCP) -> None:
    @mcp.tool(
        name="list_accounts",
        description="Household accounts (id, name, institution). Uses 6h cache. No balances.",
    )
    def tool_list_accounts() -> dict:
        try:
            return list_accounts()
        except ToolError as exc:
            return {"error": str(exc)}

    @mcp.tool(
        name="get_balances",
        description="Account balances from the shared 6h cache. Prefer this over transactions.",
    )
    def tool_get_balances() -> dict:
        try:
            return get_balances()
        except ToolError as exc:
            return {"error": str(exc)}

    @mcp.tool(
        name="get_transactions",
        description=(
            "Transactions in [start, end). start and end are unix seconds or YYYY-MM-DD. "
            "Max 90 days. Cached 6h when the stored window covers the request. Counts against "
            "the daily SimpleFIN cap when it has to fetch."
        ),
    )
    def tool_get_transactions(start: str, end: str) -> dict:
        try:
            return get_transactions(start, end)
        except ToolError as exc:
            return {"error": str(exc)}

    @mcp.tool(
        name="healthcheck",
        description=(
            "Credential present, cache age, remaining daily SimpleFIN budget, last errors."
        ),
    )
    def tool_healthcheck() -> dict:
        try:
            return healthcheck()
        except ToolError as exc:
            return {"error": str(exc)}


mcp = build_mcp()


def registered_tool_names() -> tuple[str, ...]:
    return TOOL_NAMES


def run() -> None:
    mcp.run(transport="stdio")
