import json
import os
import httpx

BASE_URL = os.getenv('TEST_API_URL', 'http://127.0.0.1:8000')


def run_tests():
    with httpx.Client(base_url=BASE_URL, timeout=180) as client:
        response = client.post('/api/eval/token', json={'profile': {'city': 'Hyderabad', 'diet': 'nonveg', 'allergens': [], 'budget': 1000}})
        response.raise_for_status()
        client.headers['Authorization'] = 'Bearer ' + response.json()['token']
        events = []
        with client.stream('POST', '/api/chat/stream', json={'message': 'Only Jain food, under 300 rupees. Search restaurants using your search tool and show options. Do not add or order anything.'}) as response:
            response.raise_for_status()
            assert 'text/event-stream' in response.headers['content-type']
            event_name = None
            data_lines = []
            for line in response.iter_lines():
                if line.startswith('event:'):
                    event_name = line[6:].strip()
                elif line.startswith('data:'):
                    data_lines.append(line[5:].lstrip())
                elif not line and event_name and data_lines:
                    payload = json.loads('\n'.join(data_lines))
                    events.append((event_name, payload))
                    print(event_name, payload.get('tool_name', ''), flush=True)
                    event_name, data_lines = None, []
        assert events and events[0][0] == 'connected'
        assert events[-1][0] == 'final_response'
        assert not any(name == 'error' for name, payload in events)
        started = [payload['tool_name'] for name, payload in events if name == 'tool_started']
        completed = [payload['tool_name'] for name, payload in events if name == 'tool_completed']
        assert started == completed and 'search_restaurants' in completed
        print('PASS: SSE lifecycle and paired tool events')
        checked_dishes = 0
        for name, payload in events:
            if name != 'tool_completed' or not payload['result']['success']:
                continue
            result = payload['result']['data']
            dishes = []
            if payload['tool_name'] == 'search_restaurants':
                for restaurant in result['restaurants']:
                    assert 'description' not in restaurant
                    dishes.extend(restaurant['matching_dishes'])
            elif payload['tool_name'] == 'get_menu':
                dishes = result['menu']
            for dish in dishes:
                assert dish['veg_type'] == 'veg' and dish['jain_friendly'] is True
                assert dish['price'] <= 300
                checked_dishes += 1
        assert checked_dishes > 0, 'No dishes returned; filtering check inconclusive'
        print(f'PASS: {checked_dishes} streamed dishes satisfy restrictions')
        final_response = events[-1][1]
        assert final_response['conversation_id'] == events[0][1]['conversation_id']
        assert final_response['requires_confirmation'] is False
        assert [trace['tool_name'] for trace in final_response['tool_executions']] == completed
        for endpoint, key, expected in [('/api/cart', 'total_item_quantity', 0), ('/api/orders', 'total_orders', 0)]:
            response = client.get(endpoint)
            response.raise_for_status()
            assert response.json()[key] == expected
        print('PASS: Final response consistency and no unauthorized mutations')
        print('ALL STREAMING TESTS PASSED')


if __name__ == '__main__':
    run_tests()
