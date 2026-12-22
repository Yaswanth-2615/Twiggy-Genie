import asyncio
import os
import httpx

BASE_URL = os.getenv('TEST_API_URL', 'http://127.0.0.1:8000')
DISH_ID = 'D2484'


async def run_tests():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60) as client:
        response = await client.post('/api/eval/token', json={'profile': {'city': 'Hyderabad', 'diet': 'veg', 'allergens': ['peanut'], 'budget': 5000}})
        response.raise_for_status()
        client.headers['Authorization'] = 'Bearer ' + response.json()['token']

        async def cart():
            response = await client.get('/api/cart')
            response.raise_for_status()
            return response.json()

        async def add(quantity=1):
            return await client.post('/api/cart/items', json={'dish_id': DISH_ID, 'quantity': quantity})

        initial = await cart()
        responses = await asyncio.gather(*(add() for _ in range(10)))
        assert all(response.status_code == 201 for response in responses), [response.status_code for response in responses]
        current = await cart()
        assert len(current['items']) == 1 and current['items'][0]['quantity'] == 10
        assert current['cart_version'] == initial['cart_version'] + 10
        print('PASS: Ten concurrent additions without lost updates')
        response = await client.put(f'/api/cart/items/{DISH_ID}', json={'quantity': 49})
        response.raise_for_status()
        before = await cart()
        responses = await asyncio.gather(add(), add())
        assert sorted(response.status_code for response in responses) == [201, 400]
        current = await cart()
        assert current['items'][0]['quantity'] == 50
        assert current['cart_version'] == before['cart_version'] + 1
        print('PASS: Concurrent quantity limit enforced')
        response = await client.put(f'/api/cart/items/{DISH_ID}', json={'quantity': 1})
        response.raise_for_status()
        preview = await client.post('/api/orders/preview')
        preview.raise_for_status()
        payload = {'confirmation_id': preview.json()['confirmation_id'], 'user_confirmed': True, 'high_value_order_confirmed': False}
        responses = await asyncio.gather(*(client.post('/api/orders/place', json=payload) for _ in range(5)))
        statuses = [response.status_code for response in responses]
        assert statuses.count(201) == 1 and statuses.count(409) == 4, statuses
        response = await client.get('/api/orders')
        response.raise_for_status()
        assert response.json()['total_orders'] == 1
        assert (await cart())['items'] == []
        print('PASS: Concurrent confirmation replay creates exactly one order')
        print('ALL CONCURRENT CART TESTS PASSED')


if __name__ == '__main__':
    asyncio.run(run_tests())
