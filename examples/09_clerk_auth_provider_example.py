"""
Example: Using the Clerk auth provider adapter with FastAPI-MCP.

This demonstrates the simplest way to add Clerk authentication to your MCP
server.  The ``ClerkProvider`` adapter takes care of configuring the OAuth
metadata proxy, dynamic client registration, and authorization endpoints
automatically.

Before running:
  1. Create a Clerk application in your Clerk dashboard.
  2. Note the domain shown on the Clerk dashboard (e.g.
     ``"my-app.clerk.accounts.dev"`` or your custom domain).
  3. Set the environment variables below, or replace the placeholders.

Environment variables:
  CLERK_DOMAIN        – e.g. "my-app.clerk.accounts.dev"
  CLERK_CLIENT_ID     – OAuth client ID
  CLERK_CLIENT_SECRET – OAuth client secret
"""

import os

from examples.shared.apps.items import app  # The FastAPI app
from examples.shared.setup import setup_logging

from fastapi_mcp import FastApiMCP, AuthConfig
from fastapi_mcp.auth.providers import ClerkProvider

setup_logging()

# --- Clerk provider setup (3 required values) -----------------------------

provider = ClerkProvider(
    domain=os.environ.get("CLERK_DOMAIN", "your-app.clerk.accounts.dev"),
    client_id=os.environ.get("CLERK_CLIENT_ID", "YOUR_CLIENT_ID"),
    client_secret=os.environ.get("CLERK_CLIENT_SECRET", "YOUR_CLIENT_SECRET"),
)

# Just pass the provider to AuthConfig — everything else is automatic.
mcp = FastApiMCP(
    app,
    auth_config=AuthConfig(auth_provider=provider),
)

mcp.mount_http()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
