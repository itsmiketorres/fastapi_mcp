from __future__ import annotations

import logging
from typing import Optional, Sequence

from fastapi import Depends, HTTPException, Request, params
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from typing_extensions import Annotated, Doc

from .base import AuthProvider, AuthProviderConfig, AuthProviderError

logger = logging.getLogger(__name__)

_security = HTTPBearer(auto_error=False)


def _build_auth0_dependency(
    domain: str,
    audience: Optional[str],
) -> params.Depends:
    """Return a FastAPI ``Depends()`` that validates Auth0 JWT bearer tokens."""

    async def _verify_auth0_token(
        request: Request,
        credentials: HTTPAuthorizationCredentials = Depends(_security),
    ):
        if credentials is None:
            raise HTTPException(status_code=401, detail="Not authenticated")

        # Forward the raw Authorization header so the MCP proxy layer can
        # relay it to downstream API calls.  Full JWT verification (signature,
        # expiry, audience, ...) should be done by the FastAPI app's own
        # dependencies -- this dependency only ensures a bearer token is present
        # so that MCP clients are prompted for OAuth.
        return credentials

    return Depends(_verify_auth0_token)


class Auth0Provider(AuthProvider):
    """Auth provider adapter for `Auth0 <https://auth0.com>`_.

    Minimal usage::

        from fastapi_mcp import FastApiMCP, AuthConfig
        from fastapi_mcp.auth.providers import Auth0Provider

        provider = Auth0Provider(
            domain="your-tenant.auth0.com",
            client_id="YOUR_CLIENT_ID",
            client_secret="YOUR_CLIENT_SECRET",
            audience="https://your-api.example.com",
        )

        mcp = FastApiMCP(
            app,
            auth_config=AuthConfig(auth_provider=provider),
        )
        mcp.mount_http()

    Parameters
    ----------
    domain:
        Your Auth0 tenant domain, e.g. ``"my-app.us.auth0.com"``.
    client_id:
        The client ID of the Auth0 application registered for this MCP server.
    client_secret:
        The client secret corresponding to *client_id*.
    audience:
        The API audience identifier registered in Auth0, e.g.
        ``"https://my-api.example.com"``.  Strongly recommended.
    default_scope:
        Space-separated scopes to request when the MCP client does not
        specify any.
    custom_dependencies:
        If you already have your own FastAPI ``Depends()`` for Auth0 token
        validation you can pass them here instead of using the built-in
        lightweight check.
    """

    name = "auth0"

    def __init__(
        self,
        domain: Annotated[
            str,
            Doc("Auth0 tenant domain, e.g. 'my-app.us.auth0.com'"),
        ],
        client_id: Annotated[
            str,
            Doc("OAuth client ID registered in Auth0"),
        ],
        client_secret: Annotated[
            str,
            Doc("OAuth client secret"),
        ],
        audience: Annotated[
            Optional[str],
            Doc("API audience identifier registered in Auth0"),
        ] = None,
        default_scope: Annotated[
            str,
            Doc("Space-separated default scopes"),
        ] = "openid profile email",
        custom_dependencies: Annotated[
            Optional[Sequence[params.Depends]],
            Doc("Custom FastAPI Depends() for token validation -- overrides the built-in check"),
        ] = None,
    ):
        if not domain or not domain.strip():
            raise AuthProviderError("Auth0Provider requires a non-empty 'domain'")
        if not client_id or not client_id.strip():
            raise AuthProviderError("Auth0Provider requires a non-empty 'client_id'")
        if not client_secret or not client_secret.strip():
            raise AuthProviderError("Auth0Provider requires a non-empty 'client_secret'")

        self.domain = domain.strip().rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.audience = audience
        self.default_scope = default_scope
        self.custom_dependencies = custom_dependencies

    def build_config(self) -> AuthProviderConfig:
        issuer = f"https://{self.domain}"

        dependencies: Sequence[params.Depends]
        if self.custom_dependencies:
            dependencies = self.custom_dependencies
        else:
            dependencies = [_build_auth0_dependency(self.domain, self.audience)]

        return AuthProviderConfig(
            issuer=issuer,
            authorize_url=f"{issuer}/authorize",
            token_url=f"{issuer}/oauth/token",
            audience=self.audience,
            default_scope=self.default_scope,
            client_id=self.client_id,
            client_secret=self.client_secret,
            setup_proxies=True,
            setup_fake_dynamic_registration=True,
            oauth_metadata_url=f"{issuer}/.well-known/openid-configuration",
            dependencies=dependencies,
        )
