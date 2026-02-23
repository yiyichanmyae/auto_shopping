"""
Real MCP server (stdio transport) for Auto Shopping.

Run:
  python server.py

Then register in Claude Desktop / Cursor as an MCP server command.
"""

import os
from typing import Optional
from urllib.parse import quote_plus

import httpx
from mcp.server.fastmcp import FastMCP

API_BASE = os.getenv("SHOPPING_API_BASE", "http://localhost:8000/api")
mcp = FastMCP("auto-shopping")


async def _api(path: str, method: str = "GET", payload: Optional[dict] = None):
    async with httpx.AsyncClient(timeout=30) as client:
        url = f"{API_BASE}{path}"
        if method == "GET":
            resp = await client.get(url)
        elif method == "POST":
            resp = await client.post(url, json=payload or {})
        elif method == "PATCH":
            resp = await client.patch(url, json=payload or {})
        else:
            raise ValueError(f"Unsupported method: {method}")
    resp.raise_for_status()
    return resp.json()


@mcp.tool()
async def search_items(query: str, category: str = "", limit: int = 24):
    """Search catalog items using LLM-assisted matching."""
    path = f"/search?query={quote_plus(query)}&limit={limit}"
    if category:
        path += f"&category={quote_plus(category)}"
    return await _api(path)


@mcp.tool()
async def refresh_user_recommendations(user_id: int):
    """Refresh recommendation list for a user."""
    return await _api(f"/recommendations/{user_id}/refresh", method="POST")


@mcp.tool()
async def get_user_recommendations(user_id: int):
    """Read current stored recommendations for a user."""
    return await _api(f"/recommendations/{user_id}")


@mcp.tool()
async def create_order(user_id: int, shipping_address: str, lines: list[dict]):
    """Create an order. Each line: {item_id, quantity, unit_price}."""
    return await _api(
        "/orders",
        method="POST",
        payload={"user_id": user_id, "shipping_address": shipping_address, "lines": lines},
    )


@mcp.tool()
async def pay_order(order_id: int, payment_method: str):
    """Confirm payment for an order. payment_method: visa|mastercard|qr."""
    return await _api(f"/orders/{order_id}/pay", method="POST", payload={"payment_method": payment_method})


@mcp.tool()
async def update_order_status(order_id: int, status: str, note: str = ""):
    """Update order tracking status. status: processing|shipped|delivered|cancelled."""
    return await _api(f"/orders/{order_id}/status", method="PATCH", payload={"status": status, "note": note})


@mcp.tool()
async def get_order(order_id: int):
    """Get order details including tracking events."""
    return await _api(f"/orders/{order_id}")


@mcp.tool()
async def train_ncf(epochs: int = 8, batch_size: int = 256, negative_ratio: int = 2):
    """Train Neural Collaborative Filtering model from interaction data."""
    return await _api(
        "/admin/ncf/train",
        method="POST",
        payload={"epochs": epochs, "batch_size": batch_size, "negative_ratio": negative_ratio},
    )


@mcp.tool()
async def ncf_info():
    """Get current NCF model metadata."""
    return await _api("/admin/ncf/info")


@mcp.tool()
async def flush_notifications():
    """Flush queued notifications to email provider (or mock sender)."""
    return await _api("/notifications/flush", method="POST")


@mcp.tool()
async def scheduler_status():
    """Inspect background job scheduler state and next run times."""
    return await _api("/admin/scheduler")


@mcp.tool()
async def run_job_now(job_name: str):
    """Run a scheduler job immediately. job_name: train_ncf|refresh_recommendations|flush_notifications."""
    return await _api("/admin/scheduler/run", method="POST", payload={"job_name": job_name})


if __name__ == "__main__":
    mcp.run(transport="stdio")
