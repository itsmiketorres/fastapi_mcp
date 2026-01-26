"""Tests for the auth provider adapter system."""

import pytest

from fastapi import Depends

from fastapi_mcp.types import AuthConfig
from fastapi_mcp.auth.providers.base import (
    AuthProvider,
    AuthProviderConfig,
    AuthProviderError,
    AuthProviderRegistry,
)
from fastapi_mcp.auth.providers.auth0 import Auth0Provider
from fastapi_mcp.auth.providers.clerk import ClerkProvider


# ---------------------------------------------------------------------------
# AuthProviderConfig
# ---------------------------------------------------------------------------


class TestAuthProviderConfig:
    def test_minimal_config(self):
        cfg = AuthProviderConfig(issuer="https://example.com")
        assert cfg.issuer == "https://example.com"
        assert cfg.default_scope == "openid profile email"
        assert cfg.setup_proxies is True
        assert cfg.setup_fake_dynamic_registration is True
        assert cfg.dependencies is None

    def test_full_config(self):
        dep = Depends(lambda: None)
        cfg = AuthProviderConfig(
            issuer="https://example.com",
            authorize_url="https://example.com/authorize",
            token_url="https://example.com/token",
            audience="https://api.example.com",
            default_scope="openid",
            client_id="cid",
            client_secret="csecret",
            setup_proxies=False,
            setup_fake_dynamic_registration=False,
            oauth_metadata_url="https://example.com/.well-known/openid-configuration",
            dependencies=[dep],
        )
        assert cfg.audience == "https://api.example.com"
        assert cfg.client_id == "cid"
        assert cfg.setup_proxies is False


# ---------------------------------------------------------------------------
# AuthProviderRegistry
# ---------------------------------------------------------------------------


class TestAuthProviderRegistry:
    def test_builtin_providers_are_registered(self):
        available = AuthProviderRegistry.available()
        assert "auth0" in available
        assert "clerk" in available

    def test_get_known_provider(self):
        assert AuthProviderRegistry.get("auth0") is Auth0Provider
        assert AuthProviderRegistry.get("clerk") is ClerkProvider

    def test_get_unknown_provider(self):
        assert AuthProviderRegistry.get("nonexistent") is None

    def test_get_with_non_string_raises(self):
        with pytest.raises(TypeError, match="must be a string"):
            AuthProviderRegistry.get(123)  # type: ignore[arg-type]

    def test_custom_provider_auto_registers(self):
        class _TestProvider(AuthProvider):
            name = "test-custom-provider"

            def build_config(self) -> AuthProviderConfig:
                return AuthProviderConfig(issuer="https://test.example.com")

        assert AuthProviderRegistry.get("test-custom-provider") is _TestProvider
        assert "test-custom-provider" in AuthProviderRegistry.available()

        # Clean up
        del AuthProviderRegistry._providers["test-custom-provider"]

    def test_provider_without_name_does_not_register(self):
        """Subclasses with an empty ``name`` should not appear in the registry."""
        before = set(AuthProviderRegistry.available())

        class _NoNameProvider(AuthProvider):
            # name is intentionally left empty (default "")
            def build_config(self) -> AuthProviderConfig:
                return AuthProviderConfig(issuer="https://x.example.com")

        after = set(AuthProviderRegistry.available())
        assert before == after


# ---------------------------------------------------------------------------
# safe_build_config
# ---------------------------------------------------------------------------


class TestSafeBuildConfig:
    def test_wraps_unexpected_exceptions(self):
        class _BrokenProvider(AuthProvider):
            name = ""

            def build_config(self) -> AuthProviderConfig:
                raise RuntimeError("something went wrong")

        provider = _BrokenProvider()
        with pytest.raises(AuthProviderError, match="failed to build its configuration"):
            provider.safe_build_config()

    def test_passes_through_auth_provider_error(self):
        class _ExplicitErrorProvider(AuthProvider):
            name = ""

            def build_config(self) -> AuthProviderConfig:
                raise AuthProviderError("explicit error")

        provider = _ExplicitErrorProvider()
        with pytest.raises(AuthProviderError, match="explicit error"):
            provider.safe_build_config()

    def test_rejects_non_config_return(self):
        class _BadReturnProvider(AuthProvider):
            name = ""

            def build_config(self):  # type: ignore[override]
                return {"issuer": "https://example.com"}

        provider = _BadReturnProvider()
        with pytest.raises(AuthProviderError, match="must return an AuthProviderConfig"):
            provider.safe_build_config()

    def test_rejects_empty_issuer(self):
        class _EmptyIssuerProvider(AuthProvider):
            name = ""

            def build_config(self) -> AuthProviderConfig:
                return AuthProviderConfig(issuer="")

        provider = _EmptyIssuerProvider()
        with pytest.raises(AuthProviderError, match="empty issuer"):
            provider.safe_build_config()


# ---------------------------------------------------------------------------
# Auth0Provider
# ---------------------------------------------------------------------------


class TestAuth0Provider:
    def test_build_config_minimal(self):
        provider = Auth0Provider(
            domain="my-tenant.us.auth0.com",
            client_id="cid",
            client_secret="csecret",
        )
        cfg = provider.build_config()

        assert cfg.issuer == "https://my-tenant.us.auth0.com"
        assert cfg.authorize_url == "https://my-tenant.us.auth0.com/authorize"
        assert cfg.token_url == "https://my-tenant.us.auth0.com/oauth/token"
        assert cfg.client_id == "cid"
        assert cfg.client_secret == "csecret"
        assert cfg.audience is None
        assert cfg.setup_proxies is True
        assert cfg.setup_fake_dynamic_registration is True
        assert cfg.oauth_metadata_url == "https://my-tenant.us.auth0.com/.well-known/openid-configuration"
        assert cfg.dependencies is not None
        assert len(cfg.dependencies) == 1

    def test_build_config_with_audience(self):
        provider = Auth0Provider(
            domain="my-tenant.us.auth0.com",
            client_id="cid",
            client_secret="csecret",
            audience="https://api.example.com",
        )
        cfg = provider.build_config()
        assert cfg.audience == "https://api.example.com"

    def test_build_config_with_custom_scope(self):
        provider = Auth0Provider(
            domain="my-tenant.us.auth0.com",
            client_id="cid",
            client_secret="csecret",
            default_scope="openid email",
        )
        cfg = provider.build_config()
        assert cfg.default_scope == "openid email"

    def test_build_config_with_custom_dependencies(self):
        custom_dep = Depends(lambda: "custom")
        provider = Auth0Provider(
            domain="my-tenant.us.auth0.com",
            client_id="cid",
            client_secret="csecret",
            custom_dependencies=[custom_dep],
        )
        cfg = provider.build_config()
        assert cfg.dependencies is not None
        assert len(cfg.dependencies) == 1
        assert cfg.dependencies[0] is custom_dep

    def test_domain_trailing_slash_stripped(self):
        provider = Auth0Provider(
            domain="my-tenant.us.auth0.com/",
            client_id="cid",
            client_secret="csecret",
        )
        cfg = provider.build_config()
        assert cfg.issuer == "https://my-tenant.us.auth0.com"

    def test_name_is_auth0(self):
        assert Auth0Provider.name == "auth0"

    def test_empty_domain_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'domain'"):
            Auth0Provider(domain="", client_id="cid", client_secret="csecret")

    def test_whitespace_domain_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'domain'"):
            Auth0Provider(domain="   ", client_id="cid", client_secret="csecret")

    def test_empty_client_id_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'client_id'"):
            Auth0Provider(domain="x.auth0.com", client_id="", client_secret="csecret")

    def test_empty_client_secret_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'client_secret'"):
            Auth0Provider(domain="x.auth0.com", client_id="cid", client_secret="")


# ---------------------------------------------------------------------------
# ClerkProvider
# ---------------------------------------------------------------------------


class TestClerkProvider:
    def test_build_config_minimal(self):
        provider = ClerkProvider(
            domain="my-app.clerk.accounts.dev",
            client_id="cid",
            client_secret="csecret",
        )
        cfg = provider.build_config()

        assert cfg.issuer == "https://my-app.clerk.accounts.dev"
        assert cfg.authorize_url == "https://my-app.clerk.accounts.dev/oauth/authorize"
        assert cfg.token_url == "https://my-app.clerk.accounts.dev/oauth/token"
        assert cfg.client_id == "cid"
        assert cfg.client_secret == "csecret"
        assert cfg.audience is None
        assert cfg.setup_proxies is True
        assert cfg.setup_fake_dynamic_registration is True
        assert cfg.oauth_metadata_url == "https://my-app.clerk.accounts.dev/.well-known/openid-configuration"
        assert cfg.dependencies is not None
        assert len(cfg.dependencies) == 1

    def test_build_config_with_custom_scope(self):
        provider = ClerkProvider(
            domain="my-app.clerk.accounts.dev",
            client_id="cid",
            client_secret="csecret",
            default_scope="openid",
        )
        cfg = provider.build_config()
        assert cfg.default_scope == "openid"

    def test_build_config_with_custom_dependencies(self):
        custom_dep = Depends(lambda: "clerk-custom")
        provider = ClerkProvider(
            domain="my-app.clerk.accounts.dev",
            client_id="cid",
            client_secret="csecret",
            custom_dependencies=[custom_dep],
        )
        cfg = provider.build_config()
        assert cfg.dependencies is not None
        assert len(cfg.dependencies) == 1
        assert cfg.dependencies[0] is custom_dep

    def test_domain_trailing_slash_stripped(self):
        provider = ClerkProvider(
            domain="my-app.clerk.accounts.dev/",
            client_id="cid",
            client_secret="csecret",
        )
        cfg = provider.build_config()
        assert cfg.issuer == "https://my-app.clerk.accounts.dev"

    def test_name_is_clerk(self):
        assert ClerkProvider.name == "clerk"

    def test_empty_domain_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'domain'"):
            ClerkProvider(domain="", client_id="cid", client_secret="csecret")

    def test_whitespace_domain_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'domain'"):
            ClerkProvider(domain="   ", client_id="cid", client_secret="csecret")

    def test_empty_client_id_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'client_id'"):
            ClerkProvider(domain="x.clerk.accounts.dev", client_id="", client_secret="csecret")

    def test_empty_client_secret_raises(self):
        with pytest.raises(AuthProviderError, match="non-empty 'client_secret'"):
            ClerkProvider(domain="x.clerk.accounts.dev", client_id="cid", client_secret="")


# ---------------------------------------------------------------------------
# AuthConfig integration with auth_provider
# ---------------------------------------------------------------------------


class TestAuthConfigWithProvider:
    def test_auth0_provider_populates_auth_config(self):
        provider = Auth0Provider(
            domain="my-tenant.us.auth0.com",
            client_id="cid",
            client_secret="csecret",
            audience="https://api.example.com",
        )
        config = AuthConfig(auth_provider=provider)

        assert config.issuer == "https://my-tenant.us.auth0.com"
        assert config.client_id == "cid"
        assert config.client_secret == "csecret"
        assert config.audience == "https://api.example.com"
        assert config.setup_proxies is True
        assert config.setup_fake_dynamic_registration is True
        assert config.dependencies is not None

    def test_clerk_provider_populates_auth_config(self):
        provider = ClerkProvider(
            domain="my-app.clerk.accounts.dev",
            client_id="cid",
            client_secret="csecret",
        )
        config = AuthConfig(auth_provider=provider)

        assert config.issuer == "https://my-app.clerk.accounts.dev"
        assert config.client_id == "cid"
        assert config.client_secret == "csecret"
        assert config.setup_proxies is True
        assert config.dependencies is not None

    def test_explicit_fields_override_provider(self):
        """Fields explicitly set on AuthConfig should NOT be overwritten by the provider."""
        provider = Auth0Provider(
            domain="my-tenant.us.auth0.com",
            client_id="provider-cid",
            client_secret="provider-csecret",
            audience="https://provider-api.example.com",
        )
        config = AuthConfig(
            auth_provider=provider,
            audience="https://my-overridden-api.example.com",
        )
        # audience was explicitly set so it should be kept
        assert config.audience == "https://my-overridden-api.example.com"
        # everything else from the provider
        assert config.issuer == "https://my-tenant.us.auth0.com"
        assert config.client_id == "provider-cid"

    def test_invalid_auth_provider_type_raises(self):
        with pytest.raises(ValueError, match="must be an instance of AuthProvider"):
            AuthConfig(auth_provider="not-a-provider")

    def test_auth_config_still_works_without_provider(self):
        """Existing usage without auth_provider should remain valid."""
        config = AuthConfig(
            issuer="https://example.com",
            client_id="cid",
            client_secret="csecret",
            setup_proxies=True,
        )
        assert config.issuer == "https://example.com"
        assert config.auth_provider is None

    def test_auth_config_dependencies_only_still_works(self):
        dep = Depends(lambda: None)
        config = AuthConfig(dependencies=[dep])
        assert config.dependencies is not None
        assert len(config.dependencies) == 1

    def test_auth_config_validation_error_no_provider_no_issuer(self):
        with pytest.raises(ValueError, match="at least one of"):
            AuthConfig()

    def test_broken_provider_surfaces_as_value_error(self):
        """AuthConfig wraps AuthProviderError into ValueError for pydantic compat."""

        class _FailProvider(AuthProvider):
            name = ""

            def build_config(self) -> AuthProviderConfig:
                raise RuntimeError("unexpected boom")

        provider = _FailProvider()
        with pytest.raises(ValueError, match="failed to build its configuration"):
            AuthConfig(auth_provider=provider)


# ---------------------------------------------------------------------------
# Custom provider subclass
# ---------------------------------------------------------------------------


class TestCustomProvider:
    def test_custom_provider_works_with_auth_config(self):
        class AcmeProvider(AuthProvider):
            name = "acme"

            def __init__(self, api_key: str):
                self.api_key = api_key

            def build_config(self) -> AuthProviderConfig:
                return AuthProviderConfig(
                    issuer="https://auth.acme.com",
                    client_id=self.api_key,
                    client_secret="acme-secret",
                    setup_proxies=True,
                )

        provider = AcmeProvider(api_key="my-key")
        config = AuthConfig(auth_provider=provider)

        assert config.issuer == "https://auth.acme.com"
        assert config.client_id == "my-key"
        assert config.client_secret == "acme-secret"

        # Clean up registry
        del AuthProviderRegistry._providers["acme"]
