"""stdio MCP server. Tools: list/balances/transactions/health only."""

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

mcp = FastMCP("deckprism")


@mcp.tool(name="list_accounts")
def tool_list_accounts() -> dict:
    try:
        return list_accounts()
    except ToolError as exc:
        return {"error": str(exc)}


@mcp.tool(name="get_balances")
def tool_get_balances() -> dict:
    try:
        return get_balances()
    except ToolError as exc:
        return {"error": str(exc)}


@mcp.tool(name="get_transactions")
def tool_get_transactions(start: str, end: str) -> dict:
    try:
        return get_transactions(start, end)
    except ToolError as exc:
        return {"error": str(exc)}


@mcp.tool(name="healthcheck")
def tool_healthcheck() -> dict:
    try:
        return healthcheck()
    except ToolError as exc:
        return {"error": str(exc)}


def registered_tool_names() -> tuple[str, ...]:
    return TOOL_NAMES


def run() -> None:
    mcp.run(transport="stdio")
