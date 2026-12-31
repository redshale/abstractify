"""MCP server exposing abstractify_code over stdio."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .hasher import DEFAULT_SEED
from .rewriter import abstract_source

server = FastMCP("abstractify")


@server.tool()
def abstractify_code(code: str, seed: str = DEFAULT_SEED, strip_comments: bool = False) -> str:
    """Deterministically rename project-defined Python identifiers in a module."""
    return abstract_source(code, seed=seed, strip_comments=strip_comments)


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
