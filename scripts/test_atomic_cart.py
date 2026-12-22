import asyncio
import os
from decimal import Decimal

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

BASE_URL = os.getenv("TEST_API_URL", "http://127.0.0.1:8000")
DISH_ID = "D2484"


async def run_tests():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60) as client:
        response = await client.post("/api/eval/token", json={"profile": {
            "city": "Hyderabad", "diet": "veg", "allergens": ["peanut"], "budget": 300,
        }})
        response.raise_for_status()
        client.headers["Authorization"] = "Bearer " + response.json()["token"]

        async def read_cart():
            response = await client.get("/api/cart")
            response.raise_for_status()
            return response.json()

        initial_cart = await read_cart()
        payload = {"dish_id": DISH_ID, "quantity": 1,
                   "expected_cart_version": initial_cart["cart_version"]}
        responses = await asyncio.gather(*(client.post("/api/cart/items", json=payload) for _ in range(2)))
        assert sorted(response.status_code for response in responses) == [201, 409]
        current_cart = await read_cart()
        assert current_cart["total_item_quantity"] == 1
        assert Decimal(str(current_cart["total"])) == Decimal("228")
        assert current_cart["cart_version"] == initial_cart["cart_version"] + 1
        print("PASS: Concurrent additions using one validated version cannot exceed budget")

        stale_update = await client.put(f"/api/cart/items/{DISH_ID}", json={
            "quantity": 2, "expected_cart_version": initial_cart["cart_version"],
        })
        assert stale_update.status_code == 409
        assert await read_cart() == current_cart
        print("PASS: Stale quantity update rejected without mutation")

        async with streamable_http_client(BASE_URL + "/mcp", http_client=client) as (incoming_stream, outgoing_stream):
            async with ClientSession(incoming_stream, outgoing_stream) as session:
                await session.initialize()
                result = await session.call_tool("add_to_cart", arguments=payload)
                assert result.is_error, result
                result = await session.call_tool("update_cart_item", arguments={
                    "dish_id": DISH_ID, "quantity": 2,
                    "expected_cart_version": initial_cart["cart_version"],
                })
                assert result.is_error, result
                assert await read_cart() == current_cart
                result = await session.call_tool("update_cart_item", arguments={
                    "dish_id": DISH_ID, "quantity": 1,
                    "expected_cart_version": current_cart["cart_version"],
                })
                assert not result.is_error, result
        print("PASS: MCP forwards stale and current cart versions")
        response = await client.post("/api/cart/items", json={"dish_id": DISH_ID, "quantity": 1})
        assert response.status_code == 201
        assert (await read_cart())["total_item_quantity"] == 2
        print("PASS: Legacy REST clients remain compatible")
        print("ALL ATOMIC CART TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(run_tests())
