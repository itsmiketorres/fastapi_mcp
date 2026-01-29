"""
FastAPI-MCP: Automatic MCP server generator for FastAPI applications.

Created by Tadata Inc. (https://github.com/tadata-org)
"""

try:
    from fastapi_mcp._version import version as __version__
except ImportError:  # pragma: no cover
    try:
        from importlib.metadata import version

        __version__ = version("fastapi-mcp")
    except Exception:
        __version__ = "0.0.0.dev0"

from .server import FastApiMCP
from .types import AuthConfig, OAuthMetadata


__all__ = [
    "FastApiMCP",
    "AuthConfig",
    "OAuthMetadata",
]
