"""
Example: Using MCP Tool Annotations with FastAPI-MCP

This example demonstrates how to use tool annotations to tell MCP clients
whether your endpoints are read-only, destructive, idempotent, etc.

Run with:
    uvicorn examples.tool_annotations:app --reload

Then connect an MCP client to http://localhost:8000/mcp
"""

from fastapi import FastAPI, Path, Query, Body
from pydantic import BaseModel
from typing import List, Optional

from fastapi_mcp import FastApiMCP, ToolAnnotations, mcp_annotations


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class Item(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    price: float
    archived: bool = False


class SearchQuery(BaseModel):
    query: str
    category: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None


# ---------------------------------------------------------------------------
# App & in-memory data
# ---------------------------------------------------------------------------

app = FastAPI(title="Tool Annotations Example", version="1.0.0")

items_db: dict[int, Item] = {
    1: Item(id=1, name="Widget", description="A useful widget", price=9.99),
    2: Item(id=2, name="Gadget", description="A fancy gadget", price=24.99),
    3: Item(id=3, name="Doohickey", price=4.99),
}


# ---------------------------------------------------------------------------
# Endpoints — automatic annotations (inferred from HTTP method)
# ---------------------------------------------------------------------------


@app.get("/items", operation_id="list_items", tags=["items"])
async def list_items(
    skip: int = Query(0, description="Items to skip"),
    limit: int = Query(10, description="Max items to return"),
) -> List[Item]:
    """List all items. Auto-inferred as read-only, idempotent."""
    return list(items_db.values())[skip : skip + limit]


@app.get("/items/{item_id}", operation_id="get_item", tags=["items"])
async def get_item(
    item_id: int = Path(..., description="The item ID"),
) -> Item:
    """Get a single item by ID. Auto-inferred as read-only, idempotent."""
    return items_db[item_id]


@app.post("/items", operation_id="create_item", tags=["items"])
async def create_item(item: Item = Body(...)) -> Item:
    """Create a new item. Auto-inferred as non-read-only, non-idempotent."""
    items_db[item.id] = item
    return item


@app.put("/items/{item_id}", operation_id="replace_item", tags=["items"])
async def replace_item(
    item_id: int = Path(...),
    item: Item = Body(...),
) -> Item:
    """Replace an item entirely. Auto-inferred as non-read-only, idempotent."""
    item.id = item_id
    items_db[item_id] = item
    return item


@app.delete("/items/{item_id}", operation_id="delete_item", tags=["items"])
async def delete_item(
    item_id: int = Path(..., description="The item ID to delete"),
) -> dict:
    """Permanently delete an item. Auto-inferred as destructive, idempotent."""
    items_db.pop(item_id, None)
    return {"deleted": item_id}


# ---------------------------------------------------------------------------
# Endpoints — decorator-based custom annotations
# ---------------------------------------------------------------------------


@app.post("/items/search", operation_id="search_items", tags=["items"])
@mcp_annotations(readOnlyHint=True, idempotentHint=True)
async def search_items(search: SearchQuery = Body(...)) -> List[Item]:
    """
    Search items using a POST body.

    Even though this is a POST endpoint, it only reads data.
    The @mcp_annotations decorator overrides the default POST annotations
    to mark this as read-only and idempotent.
    """
    results = []
    for item in items_db.values():
        if search.query.lower() in item.name.lower():
            if search.min_price and item.price < search.min_price:
                continue
            if search.max_price and item.price > search.max_price:
                continue
            results.append(item)
    return results


@app.delete("/items/{item_id}/archive", operation_id="archive_item", tags=["items"])
@mcp_annotations(destructiveHint=False)
async def archive_item(
    item_id: int = Path(..., description="The item ID to archive"),
) -> Item:
    """
    Soft-delete: archive an item without destroying it.

    Uses DELETE method but is non-destructive (data can be recovered).
    The @mcp_annotations decorator overrides destructiveHint to False.
    """
    item = items_db[item_id]
    item.archived = True
    return item


@app.patch("/items/{item_id}/price", operation_id="update_price", tags=["items"])
@mcp_annotations(idempotentHint=True, openWorldHint=False)
async def update_price(
    item_id: int = Path(...),
    price: float = Body(..., embed=True),
) -> Item:
    """
    Update just the price of an item.

    Setting price to a specific value is idempotent (doing it twice has
    the same result), and this only touches a local database.
    """
    item = items_db[item_id]
    item.price = price
    return item


# ---------------------------------------------------------------------------
# MCP server — with one constructor-level override keyed by tool name
# ---------------------------------------------------------------------------

mcp = FastApiMCP(
    app,
    # tool_annotations maps tool names to ToolAnnotations and takes highest priority,
    # overriding both @mcp_annotations decorators and HTTP-method inference.
    # Here we mark the "create_item" tool as destructive since it permanently allocates an ID.
    tool_annotations={
        "create_item": ToolAnnotations(destructiveHint=True),
    },
)

mcp.mount_http()
