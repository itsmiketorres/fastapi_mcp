"""
Template for creating a new auth provider adapter.

Copy this file, rename it to match your provider (e.g. ``keycloak.py``), and
fill in the TODOs.  The finished provider will automatically register itself
with ``AuthProviderRegistry`` when imported.

Quick checklist:
  1. Set ``name`` to a unique slug (e.g. ``"keycloak"``).
  2. Add ``__init__`` parameters for the credentials your provider needs.
  3. Validate required inputs in ``__init__`` (raise ``AuthProviderError``
     for missing or empty values).
  4. Implement ``build_config()`` to return an ``AuthProviderConfig``.
  5. (Optional) Write a helper dependency for bearer-token gating.
  6. Import your new provider in ``fastapi_mcp/auth/providers/__init__.py``.
  7. Add tests in ``tests/test_auth_providers.py``.

See ``auth0.py`` and ``clerk.py`` for working examples.
"""

from __future__ import annotations

import logging
from typing import Optional, Sequence

from fastapi import Depends, HTTPException, Request, params
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from typing_extensions import Annotated, Doc

from .base import AuthProvider, AuthProviderConfig, AuthProviderError

logger = logging.getLogger(__name__)

_security = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# Optional: lightweight bearer-token dependency
# ---------------------------------------------------------------------------
# This dependency only checks that a bearer token is present so that MCP
# clients are prompted to start an OAuth flow.  Full JWT verification
# (signature, expiry, audience, etc.) should be handled by the user's own
# FastAPI dependencies, which can be passed via ``custom_dependencies``.


def _build_dependency() -> params.Depends:
    async def _verify_token(
        request: Request,
        credentials: HTTPAuthorizationCredentials = Depends(_security),
    ):
        if credentials is None:
            raise HTTPException(status_code=401, detail="Not authenticated")
        return credentials

    return Depends(_verify_token)


# ---------------------------------------------------------------------------
# Provider class
# ---------------------------------------------------------------------------


class MyProvider(AuthProvider):
    """Auth provider adapter for **My Provider**.

    Minimal usage::

        from fastapi_mcp import FastApiMCP, AuthConfig
        from fastapi_mcp.auth.providers import MyProvider  # update import path

        provider = MyProvider(
            domain="auth.example.com",
            client_id="YOUR_CLIENT_ID",
            client_secret="YOUR_CLIENT_SECRET",
        )

        mcp = FastApiMCP(
            app,
            auth_config=AuthConfig(auth_provider=provider),
        )
        mcp.mount_http()
    """

    # TODO: Set a unique provider slug.  This is used for registry look-ups.
    # Setting a non-empty name automatically registers the class with
    # ``AuthProviderRegistry`` when the module is imported.
    name = ""  # e.g. "keycloak", "okta", "azure-ad"

    def __init__(
        self,
        # TODO: Replace / extend these parameters to match your provider's
        # required credentials and configuration.
        domain: Annotated[
            str,
            Doc("Provider domain or base URL"),
        ],
        client_id: Annotated[
            str,
            Doc("OAuth client ID"),
        ],
        client_secret: Annotated[
            str,
            Doc("OAuth client secret"),
        ],
        default_scope: Annotated[
            str,
            Doc("Space-separated default scopes"),
        ] = "openid profile email",
        custom_dependencies: Annotated[
            Optional[Sequence[params.Depends]],
            Doc("Custom FastAPI Depends() for JWT validation -- overrides the built-in check"),
        ] = None,
    ):
        # TODO: Update the class name in error messages to match your provider.
        if not domain or not domain.strip():
            raise AuthProviderError("MyProvider requires a non-empty 'domain'")
        if not client_id or not client_id.strip():
            raise AuthProviderError("MyProvider requires a non-empty 'client_id'")
        if not client_secret or not client_secret.strip():
            raise AuthProviderError("MyProvider requires a non-empty 'client_secret'")

        self.domain = domain.strip().rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.default_scope = default_scope
        self.custom_dependencies = custom_dependencies

    def build_config(self) -> AuthProviderConfig:
        # TODO: Build the correct URLs for your provider.
        issuer = f"https://{self.domain}"

        dependencies: Sequence[params.Depends]
        if self.custom_dependencies:
            dependencies = self.custom_dependencies
        else:
            dependencies = [_build_dependency()]

        return AuthProviderConfig(
            issuer=issuer,
            # TODO: Set the correct authorization and token endpoint URLs.
            authorize_url=f"{issuer}/oauth/authorize",
            token_url=f"{issuer}/oauth/token",
            # TODO: Set audience if your provider requires it, or leave as None.
            audience=None,
            default_scope=self.default_scope,
            client_id=self.client_id,
            client_secret=self.client_secret,
            setup_proxies=True,
            setup_fake_dynamic_registration=True,
            # TODO: Set the OIDC discovery URL for your provider.
            oauth_metadata_url=f"{issuer}/.well-known/openid-configuration",
            dependencies=dependencies,
        )
