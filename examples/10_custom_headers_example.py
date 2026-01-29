"""
This example shows how to forward custom HTTP headers from MCP requests to your FastAPI endpoints.

By default, only the 'authorization' header is forwarded. You can specify additional headers
using the `headers` parameter when creating the FastApiMCP instance.

In order to send custom headers from the client, the config file for the MCP server should look like this:
```json
{
  "mcpServers": {
    "remote-example": {
      "command": "npx",
      "args": [
        "mcp-remote",
        "http://localhost:8000/mcp",
        "--header",
        "Authorization:${AUTH_HEADER}",
        "--header",
        "Tenant-Id:${TENANT_ID}"
      ]
    },
    "env": {
      "AUTH_HEADER": "Bearer <your-token>",
      "TENANT_ID": "my-tenant"
    }
  }
}
```
"""

from fastapi import FastAPI, Header
from typing import Optional

from examples.shared.setup import setup_logging

from fastapi_mcp import FastApiMCP

setup_logging()

app = FastAPI()


@app.get("/items", operation_id="list_items")
async def list_items(
    tenant_id: str = Header(..., alias="tenant-id", description="Tenant identifier"),
    request_id: Optional[str] = Header(None, alias="request-id", description="Request tracing ID"),
):
    """List items for a specific tenant."""
    return {
        "tenant": tenant_id,
        "request_id": request_id,
        "items": ["item1", "item2", "item3"],
    }


@app.get("/status", operation_id="get_status")
async def get_status(
    request_id: Optional[str] = Header(None, alias="request-id", description="Request tracing ID"),
):
    """Get service status with optional request tracing."""
    return {"status": "ok", "request_id": request_id}


# Create MCP server with custom headers allowlist
mcp = FastApiMCP(
    app,
    name="Custom Headers MCP",
    headers=["authorization", "tenant-id", "request-id"],
)

# Mount the MCP server
mcp.mount_http()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
