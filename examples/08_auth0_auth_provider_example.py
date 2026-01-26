"""
Example: Using the Auth0 auth provider adapter with FastAPI-MCP.

This demonstrates the simplest way to add Auth0 authentication to your MCP
server.  The ``Auth0Provider`` adapter takes care of configuring the OAuth
metadata proxy, dynamic client registration, and authorization endpoints
automatically.

Before running:
  1. Create an Auth0 application (Regular Web Application) in your Auth0
     dashboard.
  2. Create an Auth0 API and note its identifier (audience).
  3. Set the environment variables below, or replace the placeholders.

Environment variables:
  AUTH0_DOMAIN       – e.g. "my-app.us.auth0.com"
  AUTH0_CLIENT_ID    – OAuth client ID
  AUTH0_CLIENT_SECRET– OAuth client secret
  AUTH0_AUDIENCE     – API audience identifier
"""

import os

from examples.shared.apps.items import app  # The FastAPI app
from examples.shared.setup import setup_logging

from fastapi_mcp import FastApiMCP, AuthConfig
from fastapi_mcp.auth.providers import Auth0Provider

setup_logging()

# --- Auth0 provider setup (3 required values + optional audience) ----------

provider = Auth0Provider(
    domain=os.environ.get("AUTH0_DOMAIN", "your-tenant.us.auth0.com"),
    client_id=os.environ.get("AUTH0_CLIENT_ID", "YOUR_CLIENT_ID"),
    client_secret=os.environ.get("AUTH0_CLIENT_SECRET", "YOUR_CLIENT_SECRET"),
    audience=os.environ.get("AUTH0_AUDIENCE", "https://your-api.example.com"),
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
