"""
Deprecated compatibility wrapper.
Use backend/mcp/server.py for a real MCP protocol server.
"""

from server import mcp


if __name__ == "__main__":
    mcp.run(transport="stdio")
