"""
Tests for custom HTTP header forwarding in FastAPI-MCP.

Verifies that the `headers` parameter on FastApiMCP controls which HTTP headers
are forwarded from the incoming MCP request to the underlying API tool calls.
"""

from typing import Optional

import pytest
from fastapi import FastAPI, Header

from fastapi_mcp import FastApiMCP
from fastapi_mcp.types import HTTPRequestInfo


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_app_with_header_echo() -> FastAPI:
    """Create a FastAPI app that echoes back received headers."""
    app = FastAPI(title="Header Echo API")

    @app.get("/echo-headers", operation_id="echo_headers")
    async def echo_headers(
        tenant_id: Optional[str] = Header(None, alias="tenant-id"),
        request_id: Optional[str] = Header(None, alias="request-id"),
        authorization: Optional[str] = Header(None),
    ):
        return {
            "tenant-id": tenant_id,
            "request-id": request_id,
            "authorization": authorization,
        }

    @app.get("/items", operation_id="list_items")
    async def list_items():
        return []

    return app


def _make_http_request_info(**header_overrides: str) -> HTTPRequestInfo:
    """Build an HTTPRequestInfo with the given headers."""
    return HTTPRequestInfo(
        method="GET",
        path="/echo-headers",
        headers=header_overrides,
        cookies={},
        query_params={},
        body=None,
    )


# ---------------------------------------------------------------------------
# Tests: initialization
# ---------------------------------------------------------------------------


class TestHeadersInit:
    """Tests for the `headers` parameter at construction time."""

    def test_default_headers_contains_authorization(self):
        app = _make_app_with_header_echo()
        mcp = FastApiMCP(app)
        assert "authorization" in mcp._forward_headers

    def test_default_headers_only_authorization(self):
        app = _make_app_with_header_echo()
        mcp = FastApiMCP(app)
        assert mcp._forward_headers == {"authorization"}

    def test_custom_headers_replaces_defaults(self):
        app = _make_app_with_header_echo()
        mcp = FastApiMCP(app, headers=["api-key"])
        assert mcp._forward_headers == {"api-key"}
        assert "authorization" not in mcp._forward_headers

    def test_custom_headers_multiple(self):
        app = _make_app_with_header_echo()
        mcp = FastApiMCP(app, headers=["authorization", "tenant-id", "request-id"])
        assert mcp._forward_headers == {"authorization", "tenant-id", "request-id"}

    def test_headers_stored_lowercase(self):
        app = _make_app_with_header_echo()
        mcp = FastApiMCP(app, headers=["Tenant-Id", "Authorization", "REQUEST-ID"])
        assert mcp._forward_headers == {"tenant-id", "authorization", "request-id"}

    def test_empty_headers_list(self):
        app = _make_app_with_header_echo()
        mcp = FastApiMCP(app, headers=[])
        assert mcp._forward_headers == set()


# ---------------------------------------------------------------------------
# Tests: header forwarding in _execute_api_tool
# ---------------------------------------------------------------------------


class TestHeaderForwarding:
    """Tests that headers are correctly forwarded (or dropped) during tool execution."""

    @pytest.fixture
    def app(self):
        return _make_app_with_header_echo()

    async def test_default_forwards_authorization(self, app):
        mcp = FastApiMCP(app)
        http_info = _make_http_request_info(authorization="Bearer test-token")

        result = await mcp._execute_api_tool(
            client=mcp._http_client,
            tool_name="echo_headers",
            arguments={},
            operation_map=mcp.operation_map,
            http_request_info=http_info,
        )

        assert len(result) == 1
        assert "Bearer test-token" in result[0].text

    async def test_default_drops_non_allowlisted_header(self, app):
        mcp = FastApiMCP(app)
        http_info = _make_http_request_info(
            authorization="Bearer test-token",
            **{"tenant-id": "tenant-123"},
        )

        result = await mcp._execute_api_tool(
            client=mcp._http_client,
            tool_name="echo_headers",
            arguments={},
            operation_map=mcp.operation_map,
            http_request_info=http_info,
        )

        assert len(result) == 1
        # authorization should be forwarded
        assert "Bearer test-token" in result[0].text
        # tenant-id should NOT be forwarded (not in default allowlist)
        assert "tenant-123" not in result[0].text

    async def test_custom_headers_forwarded(self, app):
        mcp = FastApiMCP(app, headers=["authorization", "tenant-id"])
        http_info = _make_http_request_info(
            authorization="Bearer abc",
            **{"tenant-id": "tenant-456"},
        )

        result = await mcp._execute_api_tool(
            client=mcp._http_client,
            tool_name="echo_headers",
            arguments={},
            operation_map=mcp.operation_map,
            http_request_info=http_info,
        )

        assert len(result) == 1
        assert "Bearer abc" in result[0].text
        assert "tenant-456" in result[0].text

    async def test_case_insensitive_matching(self, app):
        mcp = FastApiMCP(app, headers=["Tenant-Id"])
        # Incoming header is lowercase (as HTTP headers typically are)
        http_info = _make_http_request_info(**{"tenant-id": "tenant-789"})

        result = await mcp._execute_api_tool(
            client=mcp._http_client,
            tool_name="echo_headers",
            arguments={},
            operation_map=mcp.operation_map,
            http_request_info=http_info,
        )

        assert len(result) == 1
        assert "tenant-789" in result[0].text

    async def test_no_headers_forwarded_with_empty_allowlist(self, app):
        mcp = FastApiMCP(app, headers=[])
        http_info = _make_http_request_info(
            authorization="Bearer secret",
            **{"tenant-id": "tenant-000"},
        )

        result = await mcp._execute_api_tool(
            client=mcp._http_client,
            tool_name="echo_headers",
            arguments={},
            operation_map=mcp.operation_map,
            http_request_info=http_info,
        )

        assert len(result) == 1
        assert "Bearer secret" not in result[0].text
        assert "tenant-000" not in result[0].text

    async def test_no_http_request_info(self, app):
        """When http_request_info is None, the tool should still execute without error."""
        mcp = FastApiMCP(app)

        result = await mcp._execute_api_tool(
            client=mcp._http_client,
            tool_name="list_items",
            arguments={},
            operation_map=mcp.operation_map,
            http_request_info=None,
        )

        assert len(result) == 1
        assert "[]" in result[0].text

    async def test_only_allowlisted_headers_forwarded(self, app):
        """Verify that when multiple headers are sent, only allowlisted ones get through."""
        mcp = FastApiMCP(app, headers=["request-id"])
        http_info = _make_http_request_info(
            authorization="Bearer should-drop",
            **{
                "tenant-id": "should-drop-too",
                "request-id": "req-42",
            },
        )

        result = await mcp._execute_api_tool(
            client=mcp._http_client,
            tool_name="echo_headers",
            arguments={},
            operation_map=mcp.operation_map,
            http_request_info=http_info,
        )

        assert len(result) == 1
        assert "req-42" in result[0].text
        assert "should-drop" not in result[0].text
        assert "should-drop-too" not in result[0].text
