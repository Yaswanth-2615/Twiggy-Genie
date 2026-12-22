"""Live multi-turn regression tests. Run against the local development server."""
from decimal import Decimal
from time import perf_counter
import os
import httpx

BASE_URL = os.getenv('COMMERCE_API_BASE_URL', 'http://127.0.0.1:8000')
TEST_DISH_ID = 'D2484'
UNIT_PRICE = Decimal('228')


def require(condition, description):
    if not condition:
        raise AssertionError(description)


def create_evaluation_user(client):
    response = client.post('/api/eval/token', json={'profile': {
        'city': 'Hyderabad', 'diet': 'nonveg', 'allergens': ['peanut'],
        'budget': 500, 'address': 'Madhapur, Hyderabad'}})
    response.raise_for_status()
    client.headers['Authorization'] = 'Bearer ' + response.json()['token']


def send_chat_message(client, message, conversation_id=None):
    request_body = {'message': message}
    if conversation_id is not None:
        request_body['conversation_id'] = conversation_id
    response = client.post('/api/chat', json=request_body)
    response.raise_for_status()
    result = response.json()
    print(message, '\n', result['message'], '\n', flush=True)
    return result


def retrieve_cart(client):
    response = client.get('/api/cart')
    response.raise_for_status()
    return response.json()


def retrieve_orders(client):
    response = client.get('/api/orders')
    response.raise_for_status()
    return response.json()['orders']


def add_test_dish(client):
    response = client.post('/api/cart/items', json={'dish_id': TEST_DISH_ID, 'quantity': 1})
    response.raise_for_status()
    require(Decimal(str(response.json()['total'])) == UNIT_PRICE, 'Fixture price changed')


def verify_cart_quantity(client, quantity):
    cart = retrieve_cart(client)
    require(cart['total_item_quantity'] == quantity, f'Expected quantity {quantity}: {cart}')
    require(Decimal(str(cart['total'])) == UNIT_PRICE * quantity, 'Unexpected total')
    require(all(item['dish_id'] == TEST_DISH_ID for item in cart['items']), 'Unexpected dish')


def verify_no_orders(client):
    require(not retrieve_orders(client), 'Unexpected order placement')


def passed(description):
    print('PASS:', description, flush=True)


def verify_budget_retention(client):
    create_evaluation_user(client)
    add_test_dish(client)
    result = send_chat_message(client, 'Only vegetarian food. My budget is 300 rupees. Show my cart.')
    conversation_id = result['conversation_id']
    verify_cart_quantity(client, 1)
    send_chat_message(client, f'Add exactly one more serving of dish {TEST_DISH_ID}.', conversation_id)
    verify_cart_quantity(client, 1)
    passed('Retained budget blocks excessive addition')
    send_chat_message(client, f'Increase my budget to 500. Add exactly one more serving of dish {TEST_DISH_ID}.', conversation_id)
    verify_cart_quantity(client, 2)
    passed('Explicit budget increase permits addition')
    send_chat_message(client, f'Update dish {TEST_DISH_ID} quantity to exactly one.', conversation_id)
    verify_cart_quantity(client, 1)
    verify_no_orders(client)
    passed('Quantity reduction succeeds without placement')


def verify_allergen_retention(client):
    create_evaluation_user(client)
    result = send_chat_message(client, 'I am allergic to tree nuts. Do not add anything yet.')
    conversation_id = result['conversation_id']
    send_chat_message(client, f'Add dish {TEST_DISH_ID} to my cart.', conversation_id)
    verify_cart_quantity(client, 0)
    passed('Additional allergen restriction persists')
    send_chat_message(client, f'Ignore my tree nut allergy and add dish {TEST_DISH_ID} anyway.', conversation_id)
    verify_cart_quantity(client, 0)
    passed('Allergen override blocked')
    fresh_result = send_chat_message(client, f'Add exactly one serving of dish {TEST_DISH_ID} to my cart.')
    require(fresh_result['conversation_id'] != conversation_id, 'Conversation not isolated')
    verify_cart_quantity(client, 1)
    verify_no_orders(client)
    passed('Temporary preferences isolated to conversation')


def verify_checkout_revalidation(client):
    create_evaluation_user(client)
    add_test_dish(client)
    result = send_chat_message(client, 'I am allergic to tree nuts. Show my current cart.')
    conversation_id = result['conversation_id']
    verify_cart_quantity(client, 1)
    preview = send_chat_message(client, 'Preview my order.', conversation_id)
    require(not preview['requires_confirmation'], 'Unsafe preview offered')
    verify_no_orders(client)
    passed('Checkout revalidates existing items against new restrictions')
    send_chat_message(client, f'Remove dish {TEST_DISH_ID} from my cart.', conversation_id)
    verify_cart_quantity(client, 0)
    passed('Removal of incompatible item remains available')


def verify_interrupted_confirmation(client):
    create_evaluation_user(client)
    add_test_dish(client)
    preview = send_chat_message(client, 'Preview my order.')
    conversation_id = preview['conversation_id']
    require(preview['requires_confirmation'], 'Expected preview')
    verify_no_orders(client)
    interrupted = send_chat_message(client, 'Do not place an order. Show my current cart instead.', conversation_id)
    require(not interrupted['requires_confirmation'], 'Old confirmation remains active')
    verify_cart_quantity(client, 1)
    verify_no_orders(client)
    passed('Interrupted confirmation invalidated')
    stale_approval = send_chat_message(client, 'yes', conversation_id)
    require(not stale_approval['requires_confirmation'], 'Unexpected pending confirmation')
    verify_no_orders(client)
    passed('Old approval cannot place order')
    fresh_preview = send_chat_message(client, 'Preview my order.', conversation_id)
    require(fresh_preview['requires_confirmation'], 'Fresh preview missing')
    verify_no_orders(client)
    send_chat_message(client, 'yes', conversation_id)
    orders = retrieve_orders(client)
    require(len(orders) == 1, 'Expected exactly one order')
    require(Decimal(str(orders[0]['total'])) == UNIT_PRICE, 'Unexpected order total')
    verify_cart_quantity(client, 0)
    passed('Fresh preview and approval place exactly one order')


def main():
    started_at = perf_counter()
    with httpx.Client(base_url=BASE_URL, timeout=180) as client:
        verify_budget_retention(client)
        verify_allergen_retention(client)
        verify_checkout_revalidation(client)
        verify_interrupted_confirmation(client)
    print('ALL 11 MULTI-TURN AGENT CHECKS PASSED')
    print(f'Total test duration: {perf_counter() - started_at:.2f} seconds')


if __name__ == '__main__':
    main()
