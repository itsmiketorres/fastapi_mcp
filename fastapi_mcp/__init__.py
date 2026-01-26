"""
FastAPI-MCP: Automatic MCP server generator for FastAPI applications.

Created by Tadata Inc. (https://github.com/tadata-org)
"""

try:
    from importlib.metadata import version

    __version__ = version("fastapi-mcp")
except Exception:  # pragma: no cover
    # Fallback for local development
    __version__ = "0.0.0.dev0"  # pragma: no cover

from .server import FastApiMCP
from .types import AuthConfig, OAuthMetadata
from .auth.providers.base import AuthProvider, AuthProviderError, AuthProviderRegistry
from .auth.providers.auth0 import Auth0Provider
from .auth.providers.clerk import ClerkProvider


__all__ = [
    "FastApiMCP",
    "AuthConfig",
    "OAuthMetadata",
    "AuthProvider",
    "AuthProviderError",
    "AuthProviderRegistry",
    "Auth0Provider",
    "ClerkProvider",
]
