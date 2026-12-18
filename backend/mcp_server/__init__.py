"""MCP Ticket Tools Server (feature 017).

A standalone stdio MCP server exposing typed tools over the existing domain
services. ONE-WAY dependency boundary: this package imports `app.*`; nothing
under `app/` may ever import `mcp_server` (enforced by
tests/unit/test_mcp_boundary.py). Launch with `python -m mcp_server`.
"""
