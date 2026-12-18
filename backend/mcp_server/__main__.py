"""`python -m mcp_server` entrypoint — runs the FastMCP app on stdio.

The MCP client (e.g. Claude Desktop / Claude Code) spawns and manages this
process; stdio is the entire transport (research D1).
"""

from mcp_server.server import mcp, register_tools


def main() -> None:
    register_tools()
    mcp.run()  # stdio is fastmcp's default transport


if __name__ == "__main__":
    main()
