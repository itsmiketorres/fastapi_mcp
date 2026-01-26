from __future__ import annotations

import logging
from typing import Optional, Sequence

from fastapi import Depends, HTTPException, Request, params
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from typing_extensions import Annotated, Doc

from .base import AuthProvider, AuthProviderConfig, AuthProviderError

logger = logging.getLogger(__name__)

_security = HTTPBearer(auto_error=False)


def _build_clerk_dependency() -> params.Depends:
    """Return a FastAPI ``Depends()`` that checks for a bearer token.

    This is a lightweight gate that ensures a bearer token is present so the
    MCP client knows to start the OAuth flow.  Full JWT verification (using
    Clerk's JWKS, checking ``azp``, etc.) should be handled by your own
    FastAPI dependencies.
    """

    async def _verify_clerk_token(
        request: Request,
        credentials: HTTPAuthorizationCredentials = Depends(_security),
    ):
        if credentials is None:
            raise HTTPException(status_code=401, detail="Not authenticated")
        return credentials

    return Depends(_verify_clerk_token)


class ClerkProvider(AuthProvider):
    """Auth provider adapter for `Clerk <https://clerk.com>`_.

    Clerk uses a slightly non-standard OIDC setup:

    * The issuer URL is ``https://<your-domain>.clerk.accounts.dev`` (or your
      custom domain).
    * The OIDC discovery document lives at
      ``<issuer>/.well-known/openid-configuration``.
    * Authorization and token endpoints are under the Clerk Frontend API
      domain.

    Because Clerk's OIDC metadata already includes ``authorization_endpoint``
    and ``token_endpoint``, the adapter configures the proxy layer to fetch
    and relay that metadata automatically.

    Minimal usage::

        from fastapi_mcp import FastApiMCP, AuthConfig
        from fastapi_mcp.auth.providers import ClerkProvider

        provider = ClerkProvider(
            domain="your-app.clerk.accounts.dev",
            client_id="YOUR_CLERK_CLIENT_ID",
            client_secret="YOUR_CLERK_CLIENT_SECRET",
        )

        mcp = FastApiMCP(
            app,
            auth_config=AuthConfig(auth_provider=provider),
        )
        mcp.mount_http()

    Parameters
    ----------
    domain:
        Your Clerk domain, e.g. ``"my-app.clerk.accounts.dev"`` or a custom
        domain you configured in the Clerk dashboard.
    client_id:
        The OAuth client ID from your Clerk application settings.
    client_secret:
        The OAuth client secret from your Clerk application settings.
    default_scope:
        Space-separated scopes to request when the MCP client does not
        specify any.
    authorized_parties:
        Optional list of allowed ``azp`` claims.  Not enforced by this
        adapter -- pass your own ``custom_dependencies`` if you need strict
        ``azp`` validation.
    custom_dependencies:
        If you already have your own FastAPI ``Depends()`` for Clerk JWT
        validation you can pass them here instead of using the built-in
        lightweight check.
    """

    name = "clerk"

    def __init__(
        self,
        domain: Annotated[
            str,
            Doc("Clerk domain, e.g. 'my-app.clerk.accounts.dev'"),
        ],
        client_id: Annotated[
            str,
            Doc("OAuth client ID from Clerk"),
        ],
        client_secret: Annotated[
            str,
            Doc("OAuth client secret from Clerk"),
        ],
        default_scope: Annotated[
            str,
            Doc("Space-separated default scopes"),
        ] = "openid profile email",
        authorized_parties: Annotated[
            Optional[list[str]],
            Doc("Allowed azp claims (not enforced by default -- use custom_dependencies for strict checking)"),
        ] = None,
        custom_dependencies: Annotated[
            Optional[Sequence[params.Depends]],
            Doc("Custom FastAPI Depends() for Clerk JWT validation -- overrides the built-in check"),
        ] = None,
    ):
        if not domain or not domain.strip():
            raise AuthProviderError("ClerkProvider requires a non-empty 'domain'")
        if not client_id or not client_id.strip():
            raise AuthProviderError("ClerkProvider requires a non-empty 'client_id'")
        if not client_secret or not client_secret.strip():
            raise AuthProviderError("ClerkProvider requires a non-empty 'client_secret'")

        self.domain = domain.strip().rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.default_scope = default_scope
        self.authorized_parties = authorized_parties
        self.custom_dependencies = custom_dependencies

    def build_config(self) -> AuthProviderConfig:
        issuer = f"https://{self.domain}"

        dependencies: Sequence[params.Depends]
        if self.custom_dependencies:
            dependencies = self.custom_dependencies
        else:
            dependencies = [_build_clerk_dependency()]

        return AuthProviderConfig(
            issuer=issuer,
            authorize_url=f"{issuer}/oauth/authorize",
            token_url=f"{issuer}/oauth/token",
            audience=None,
            default_scope=self.default_scope,
            client_id=self.client_id,
            client_secret=self.client_secret,
            setup_proxies=True,
            setup_fake_dynamic_registration=True,
            oauth_metadata_url=f"{issuer}/.well-known/openid-configuration",
            dependencies=dependencies,
        )
