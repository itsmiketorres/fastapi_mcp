from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Sequence

from fastapi import params
from pydantic import BaseModel

from fastapi_mcp.types import OAuthMetadata

logger = logging.getLogger(__name__)


class AuthProviderConfig(BaseModel):
    """Configuration returned by an auth provider adapter.

    This is the normalized output that ``AuthConfig`` consumes so that all
    provider-specific details are translated into the fields FastAPI-MCP
    already understands.
    """

    issuer: str
    authorize_url: Optional[str] = None
    token_url: Optional[str] = None
    audience: Optional[str] = None
    default_scope: str = "openid profile email"
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    setup_proxies: bool = True
    setup_fake_dynamic_registration: bool = True
    oauth_metadata_url: Optional[str] = None
    custom_oauth_metadata: Optional[OAuthMetadata] = None
    dependencies: Optional[Sequence[params.Depends]] = None

    model_config = {"arbitrary_types_allowed": True}


class AuthProviderError(Exception):
    """Raised when an auth provider fails to build its configuration."""


class AuthProvider(ABC):
    """Base class for authentication provider adapters.

    Subclass this to add support for a new OAuth / OIDC provider.  The only
    method you **must** implement is :meth:`build_config`; everything else
    has sensible defaults.

    Example -- minimal custom provider::

        class MyProvider(AuthProvider):
            name = "my-provider"

            def __init__(self, domain: str, client_id: str, client_secret: str):
                self.domain = domain
                self.client_id = client_id
                self.client_secret = client_secret

            def build_config(self) -> AuthProviderConfig:
                return AuthProviderConfig(
                    issuer=f"https://{self.domain}",
                    client_id=self.client_id,
                    client_secret=self.client_secret,
                )
    """

    name: str = ""

    @abstractmethod
    def build_config(self) -> AuthProviderConfig:
        """Return a normalized :class:`AuthProviderConfig`.

        This is the single integration point.  Translate provider-specific
        settings (domain, API keys, JWKS endpoints, ...) into the generic
        config that FastAPI-MCP's ``AuthConfig`` understands.
        """
        ...

    def safe_build_config(self) -> AuthProviderConfig:
        """Call :meth:`build_config` with error handling.

        Wraps the subclass implementation so that unexpected exceptions are
        surfaced as a clear :class:`AuthProviderError` instead of a raw
        traceback.
        """
        try:
            config = self.build_config()
        except AuthProviderError:
            raise
        except Exception as exc:
            raise AuthProviderError(f"Auth provider {self.name!r} failed to build its configuration: {exc}") from exc

        if not isinstance(config, AuthProviderConfig):
            raise AuthProviderError(
                f"Auth provider {self.name!r} build_config() must return an "
                f"AuthProviderConfig instance, got {type(config).__name__}"
            )

        if not config.issuer:
            raise AuthProviderError(f"Auth provider {self.name!r} returned a config with an empty issuer")

        return config

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if cls.name:
            AuthProviderRegistry.register(cls)


class AuthProviderRegistry:
    """Global registry of known auth-provider adapters.

    Providers register themselves automatically when their class is defined
    (via ``__init_subclass__``), so importing the module is enough.
    """

    _providers: Dict[str, type[AuthProvider]] = {}

    @classmethod
    def register(cls, provider_cls: type[AuthProvider]) -> None:
        if not isinstance(provider_cls, type) or not issubclass(provider_cls, AuthProvider):
            raise TypeError(f"Expected an AuthProvider subclass, got {type(provider_cls).__name__}")
        name = provider_cls.name
        if not name or not isinstance(name, str):
            raise ValueError("AuthProvider subclass must have a non-empty string 'name' attribute")
        if name in cls._providers:
            logger.debug(f"Overriding previously registered auth provider: {name}")
        cls._providers[name] = provider_cls

    @classmethod
    def get(cls, name: str) -> Optional[type[AuthProvider]]:
        if not isinstance(name, str):
            raise TypeError(f"Provider name must be a string, got {type(name).__name__}")
        return cls._providers.get(name)

    @classmethod
    def available(cls) -> List[str]:
        return sorted(cls._providers.keys())
