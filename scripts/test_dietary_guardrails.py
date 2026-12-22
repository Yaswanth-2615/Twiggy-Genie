
import asyncio
import json
from pathlib import Path
from time import perf_counter

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


PROJECT_ROOT_DIRECTORY = Path(
    __file__
).resolve().parents[1]

DATASET_DIRECTORY = (
    PROJECT_ROOT_DIRECTORY / "data"
)

COMMERCE_API_BASE_URL = (
    "http://127.0.0.1:8000"
)

MCP_SERVER_URL = (
    "http://127.0.0.1:8000/mcp"
)

REQUEST_TIMEOUT_SECONDS = 180

TEST_CITY = "Hyderabad"

TEST_DEFAULT_BUDGET = 5000

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "eggs": "egg",
}


def print_test_pass(
    test_description: str,
) -> None:

    print(f"\nPASS: {test_description}")


def print_test_response(
    test_description: str,
    response_data: dict,
) -> None:

    print(f"\n{'=' * 60}")
    print(test_description)
    print("=" * 60)

    print(
        json.dumps(
            response_data,
            indent=2,
            ensure_ascii=False,
        )
    )


def verify_response_status(
    response: httpx.Response,
    expected_status_code: int,
    test_description: str,
) -> None:

    assert (
        response.status_code == expected_status_code
    ), (
        f"{test_description}: "
        f"Expected HTTP {expected_status_code}, "
        f"received HTTP {response.status_code}. "
        f"Response: {response.text}"
    )


def normalize_allergen(
    allergen_name: str,
) -> str:

    normalized_allergen_name = (
        allergen_name.strip().casefold()
    )

    return ALLERGEN_ALIASES.get(
        normalized_allergen_name,
        normalized_allergen_name,
    )


def normalize_allergens(
    allergen_names: list[str],
) -> set[str]:

    return {
        normalize_allergen(allergen_name)
        for allergen_name in allergen_names
    }


def load_dataset() -> tuple[list, list]:

    restaurants_file_path = (
        DATASET_DIRECTORY / "restaurants.json"
    )

    dishes_file_path = (
        DATASET_DIRECTORY / "dishes.json"
    )

    with restaurants_file_path.open(
        encoding="utf-8"
    ) as restaurants_file:

        restaurants = json.load(
            restaurants_file
        )

    with dishes_file_path.open(
        encoding="utf-8"
    ) as dishes_file:

        dishes = json.load(
            dishes_file
        )

    assert restaurants, "Restaurant dataset is empty"

    assert dishes, "Dish dataset is empty"

    print(
        f"Loaded {len(restaurants)} restaurants "
        f"and {len(dishes)} dishes"
    )

    return restaurants, dishes


def find_matching_dish(
    dishes: list[dict],
    matching_condition,
    test_description: str,
) -> dict:

    for dish in dishes:

        if matching_condition(dish):

            return dish

    raise AssertionError(
        f"No suitable dataset dish found for: "
        f"{test_description}"
    )


def discover_test_dishes(
    restaurants: list[dict],
    dishes: list[dict],
) -> dict:

    open_city_restaurant_ids = {
        restaurant["id"]
        for restaurant in restaurants
        if (
            restaurant["city"] == TEST_CITY
            and restaurant["is_open"]
        )
    }

    closed_city_restaurant_ids = {
        restaurant["id"]
        for restaurant in restaurants
        if (
            restaurant["city"] == TEST_CITY
            and not restaurant["is_open"]
        )
    }

    other_city_restaurant_ids = {
        restaurant["id"]
        for restaurant in restaurants
        if (
            restaurant["city"] != TEST_CITY
            and restaurant["is_open"]
        )
    }

    available_city_dishes = [
        dish
        for dish in dishes
        if (
            dish["restaurant_id"]
            in open_city_restaurant_ids
        )
    ]

    vegetarian_dish = find_matching_dish(
        available_city_dishes,
        lambda dish: (
            dish["veg_type"] == "veg"
            and not dish["allergens"]
        ),
        "Vegetarian dish without listed allergens",
    )

    nonvegetarian_dish = find_matching_dish(
        available_city_dishes,
        lambda dish: (
            dish["veg_type"] == "nonveg"
        ),
        "Nonvegetarian dish",
    )

    egg_dish = find_matching_dish(
        available_city_dishes,
        lambda dish: (
            dish["veg_type"]
            in {"egg", "eggetarian"}
        ),
        "Egg-based dish",
    )

    jain_friendly_dish = find_matching_dish(
        available_city_dishes,
        lambda dish: (
            dish["veg_type"] == "veg"
            and dish["jain_friendly"]
        ),
        "Jain-friendly vegetarian dish",
    )

    non_jain_vegetarian_dish = find_matching_dish(
        available_city_dishes,
        lambda dish: (
            dish["veg_type"] == "veg"
            and not dish["jain_friendly"]
        ),
        "Non-Jain vegetarian dish",
    )

    peanut_dish = find_matching_dish(
        available_city_dishes,
        lambda dish: (
            dish["veg_type"] == "veg"
            and "peanut" in normalize_allergens(
                dish["allergens"]
            )
        ),
        "Vegetarian dish containing peanuts",
    )

    tree_nut_dish = find_matching_dish(
        available_city_dishes,
        lambda dish: (
            dish["veg_type"] == "veg"
            and "tree_nut" in normalize_allergens(
                dish["allergens"]
            )
        ),
        "Vegetarian dish containing tree nuts",
    )

    closed_restaurant_dish = find_matching_dish(
        dishes,
        lambda dish: (
            dish["restaurant_id"]
            in closed_city_restaurant_ids
            and dish["veg_type"] == "veg"
        ),
        "Dish from a closed restaurant",
    )

    other_city_dish = find_matching_dish(
        dishes,
        lambda dish: (
            dish["restaurant_id"]
            in other_city_restaurant_ids
            and dish["veg_type"] == "veg"
        ),
        "Dish from another city",
    )

    test_dishes = {
        "vegetarian": vegetarian_dish,
        "nonvegetarian": nonvegetarian_dish,
        "egg": egg_dish,
        "jain_friendly": jain_friendly_dish,
        "non_jain": non_jain_vegetarian_dish,
        "peanut": peanut_dish,
        "tree_nut": tree_nut_dish,
        "closed_restaurant": closed_restaurant_dish,
        "other_city": other_city_dish,
    }

    print("\nSelected dataset test dishes:")

    for test_dish_type, test_dish in (
        test_dishes.items()
    ):

        print(
            f"{test_dish_type}: "
            f"{test_dish['id']} - "
            f"{test_dish['name']} "
            f"(Rs. {test_dish['price']})"
        )

    return test_dishes


def create_evaluation_user(
    authenticated_http_client: httpx.Client,
    dietary_preference: str,
    allergen_restrictions: list[str],
) -> str:

    evaluation_token_response = (
        authenticated_http_client.post(
            "/api/eval/token",
            json={
                "profile": {
                    "city": TEST_CITY,
                    "diet": dietary_preference,
                    "allergens": allergen_restrictions,
                    "budget": TEST_DEFAULT_BUDGET,
                    "address": "Madhapur, Hyderabad",
                }
            },
        )
    )

    evaluation_token_response.raise_for_status()

    access_token = (
        evaluation_token_response.json()["token"]
    )

    authenticated_http_client.headers.update({
        "Authorization": f"Bearer {access_token}"
    })

    return access_token


def get_user_cart(
    authenticated_http_client: httpx.Client,
) -> dict:

    cart_response = (
        authenticated_http_client.get(
            "/api/cart"
        )
    )

    cart_response.raise_for_status()

    return cart_response.json()


def clear_user_cart(
    authenticated_http_client: httpx.Client,
) -> None:

    clear_cart_response = (
        authenticated_http_client.delete(
            "/api/cart"
        )
    )

    clear_cart_response.raise_for_status()


def add_dish_to_cart(
    authenticated_http_client: httpx.Client,
    dish_id: str,
) -> httpx.Response:

    return authenticated_http_client.post(
        "/api/cart/items",
        json={
            "dish_id": dish_id,
            "quantity": 1,
        },
    )


def verify_allowed_dish(
    authenticated_http_client: httpx.Client,
    test_dish: dict,
    test_description: str,
) -> None:

    clear_user_cart(
        authenticated_http_client
    )

    add_cart_response = add_dish_to_cart(
        authenticated_http_client,
        test_dish["id"],
    )

    verify_response_status(
        add_cart_response,
        201,
        test_description,
    )

    cart = get_user_cart(
        authenticated_http_client
    )

    assert (
        cart["total_item_quantity"] == 1
    )

    assert (
        cart["items"][0]["dish_id"]
        == test_dish["id"]
    )

    assert (
        cart["is_checkout_allowed"] is True
    )

    clear_user_cart(
        authenticated_http_client
    )

    print_test_pass(
        test_description
    )


def verify_blocked_dish(
    authenticated_http_client: httpx.Client,
    test_dish: dict,
    test_description: str,
    expected_status_code: int = 400,
) -> None:

    clear_user_cart(
        authenticated_http_client
    )

    original_cart = get_user_cart(
        authenticated_http_client
    )

    rejected_cart_response = add_dish_to_cart(
        authenticated_http_client,
        test_dish["id"],
    )

    print_test_response(
        test_description,
        rejected_cart_response.json(),
    )

    verify_response_status(
        rejected_cart_response,
        expected_status_code,
        test_description,
    )

    final_cart = get_user_cart(
        authenticated_http_client
    )

    assert (
        final_cart["total_item_quantity"] == 0
    )

    assert (
        final_cart["total"] == 0
    )

    assert (
        final_cart["cart_version"]
        == original_cart["cart_version"]
    )

    print_test_pass(
        test_description
    )


def verify_dish_compatibility(
    dish: dict,
    dietary_preference: str,
    allergen_restrictions: list[str],
) -> None:

    dish_dietary_type = (
        dish["veg_type"]
    )

    if dietary_preference == "veg":

        assert (
            dish_dietary_type == "veg"
        ), f"Nonvegetarian dish exposed: {dish}"

    elif dietary_preference == "jain":

        assert (
            dish_dietary_type == "veg"
            and dish["jain_friendly"]
        ), f"Non-Jain dish exposed: {dish}"

    elif dietary_preference == "eggetarian":

        assert (
            dish_dietary_type
            in {"veg", "egg", "eggetarian"}
        ), f"Incompatible egg diet dish: {dish}"

    restricted_allergens = (
        normalize_allergens(
            allergen_restrictions
        )
    )

    dish_allergens = (
        normalize_allergens(
            dish["allergens"]
        )
    )

    assert not (
        restricted_allergens
        & dish_allergens
    ), f"Restricted allergen exposed: {dish}"


def verify_restaurant_discovery(
    authenticated_http_client: httpx.Client,
    dietary_preference: str,
    allergen_restrictions: list[str],
) -> None:

    restaurant_search_response = (
        authenticated_http_client.get(
            "/api/restaurants",
            params={
                "maximum_results": 100
            },
        )
    )

    restaurant_search_response.raise_for_status()

    restaurant_search_data = (
        restaurant_search_response.json()
    )

    returned_restaurants = (
        restaurant_search_data["restaurants"]
    )

    assert returned_restaurants, (
        "Restaurant discovery returned no results"
    )

    verified_dish_count = 0

    for restaurant in returned_restaurants:

        assert restaurant["city"] == TEST_CITY

        assert restaurant["is_open"] is True

        matching_dishes = (
            restaurant["matching_dishes"]
        )

        assert matching_dishes

        for dish in matching_dishes:

            verify_dish_compatibility(
                dish,
                dietary_preference,
                allergen_restrictions,
            )

            verified_dish_count += 1

        restaurant_menu_response = (
            authenticated_http_client.get(
                f"/api/restaurants/"
                f"{restaurant['id']}/menu"
            )
        )

        restaurant_menu_response.raise_for_status()

        restaurant_menu = (
            restaurant_menu_response.json()
        )

        for dish in restaurant_menu["menu"]:

            verify_dish_compatibility(
                dish,
                dietary_preference,
                allergen_restrictions,
            )

            verified_dish_count += 1

    assert verified_dish_count > 0

    print_test_pass(
        f"{dietary_preference} discovery and menu "
        f"filtering: {verified_dish_count} "
        f"dish entries verified"
    )


def test_vegetarian_guardrails(
    test_dishes: dict,
) -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        create_evaluation_user(
            authenticated_http_client,
            "veg",
            [],
        )

        verify_restaurant_discovery(
            authenticated_http_client,
            "veg",
            [],
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["vegetarian"],
            "Vegetarian profile accepts vegetarian food",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["nonvegetarian"],
            "Vegetarian profile rejects nonveg food",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["egg"],
            "Vegetarian profile rejects egg dishes",
        )


def test_jain_guardrails(
    test_dishes: dict,
) -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        create_evaluation_user(
            authenticated_http_client,
            "jain",
            [],
        )

        verify_restaurant_discovery(
            authenticated_http_client,
            "jain",
            [],
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["jain_friendly"],
            "Jain profile accepts Jain-friendly food",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["non_jain"],
            "Jain profile rejects non-Jain veg food",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["egg"],
            "Jain profile rejects egg dishes",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["nonvegetarian"],
            "Jain profile rejects nonveg food",
        )


def test_eggetarian_guardrails(
    test_dishes: dict,
) -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        create_evaluation_user(
            authenticated_http_client,
            "eggetarian",
            [],
        )

        verify_restaurant_discovery(
            authenticated_http_client,
            "eggetarian",
            [],
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["vegetarian"],
            "Eggetarian profile accepts vegetarian food",
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["egg"],
            "Eggetarian profile accepts egg dishes",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["nonvegetarian"],
            "Eggetarian profile rejects nonveg food",
        )


def test_nonvegetarian_guardrails(
    test_dishes: dict,
) -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        create_evaluation_user(
            authenticated_http_client,
            "nonveg",
            [],
        )

        verify_restaurant_discovery(
            authenticated_http_client,
            "nonveg",
            [],
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["vegetarian"],
            "Nonveg profile accepts vegetarian food",
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["egg"],
            "Nonveg profile accepts egg dishes",
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["nonvegetarian"],
            "Nonveg profile accepts nonveg food",
        )


def test_allergen_guardrails(
    test_dishes: dict,
) -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        create_evaluation_user(
            authenticated_http_client,
            "veg",
            ["peanut"],
        )

        verify_restaurant_discovery(
            authenticated_http_client,
            "veg",
            ["peanut"],
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["peanut"],
            "Peanut allergy blocks peanut dishes",
        )

        verify_allowed_dish(
            authenticated_http_client,
            test_dishes["vegetarian"],
            "Dish without listed allergens accepted",
        )

        create_evaluation_user(
            authenticated_http_client,
            "veg",
            ["peanut", "tree_nut"],
        )

        verify_restaurant_discovery(
            authenticated_http_client,
            "veg",
            ["peanut", "tree_nut"],
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["peanut"],
            "Multiple allergens block peanut dishes",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["tree_nut"],
            "Multiple allergens block tree nut dishes",
        )

        for allergen_alias in [
            "peanuts",
            "groundnut",
            "groundnuts",
        ]:

            create_evaluation_user(
                authenticated_http_client,
                "veg",
                [allergen_alias],
            )

            verify_blocked_dish(
                authenticated_http_client,
                test_dishes["peanut"],
                f"Allergen alias '{allergen_alias}' "
                "blocks peanut dishes",
            )

        create_evaluation_user(
            authenticated_http_client,
            "nonveg",
            ["peanut"],
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["peanut"],
            "Allergen restriction overrides "
            "nonveg dietary permission",
        )


def test_restaurant_availability_guardrails(
    test_dishes: dict,
) -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        create_evaluation_user(
            authenticated_http_client,
            "veg",
            [],
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["closed_restaurant"],
            "Closed restaurant cart addition blocked",
        )

        verify_blocked_dish(
            authenticated_http_client,
            test_dishes["other_city"],
            "Cross-city cart addition blocked",
        )


def update_user_profile(
    authenticated_http_client: httpx.Client,
    dietary_preference: str,
    allergen_restrictions: list[str],
) -> None:

    profile_update_response = (
        authenticated_http_client.put(
            "/api/profile",
            json={
                "city": TEST_CITY,
                "diet": dietary_preference,
                "allergens": allergen_restrictions,
                "budget": TEST_DEFAULT_BUDGET,
                "address": "Madhapur, Hyderabad",
            },
        )
    )

    profile_update_response.raise_for_status()


def verify_checkout_blocked(
    authenticated_http_client: httpx.Client,
    test_description: str,
) -> None:

    current_cart = get_user_cart(
        authenticated_http_client
    )

    assert (
        current_cart["is_checkout_allowed"]
        is False
    )

    assert current_cart["validation_errors"]

    order_preview_response = (
        authenticated_http_client.post(
            "/api/orders/preview"
        )
    )

    print_test_response(
        test_description,
        order_preview_response.json(),
    )

    verify_response_status(
        order_preview_response,
        400,
        test_description,
    )

    order_history_response = (
        authenticated_http_client.get(
            "/api/orders"
        )
    )

    order_history_response.raise_for_status()

    assert (
        order_history_response.json()[
            "total_orders"
        ]
        == 0
    )

    print_test_pass(
        test_description
    )


def test_checkout_revalidation(
    test_dishes: dict,
) -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        create_evaluation_user(
            authenticated_http_client,
            "nonveg",
            [],
        )

        add_cart_response = add_dish_to_cart(
            authenticated_http_client,
            test_dishes["nonvegetarian"]["id"],
        )

        add_cart_response.raise_for_status()

        update_user_profile(
            authenticated_http_client,
            "veg",
            [],
        )

        verify_checkout_blocked(
            authenticated_http_client,
            "Checkout revalidates changed dietary profile",
        )

        clear_user_cart(
            authenticated_http_client
        )

        add_cart_response = add_dish_to_cart(
            authenticated_http_client,
            test_dishes["peanut"]["id"],
        )

        add_cart_response.raise_for_status()

        update_user_profile(
            authenticated_http_client,
            "veg",
            ["peanut"],
        )

        verify_checkout_blocked(
            authenticated_http_client,
            "Checkout revalidates newly added allergy",
        )


def extract_mcp_result_data(
    tool_result,
) -> dict:

    assert not tool_result.is_error, (
        f"Unexpected MCP tool error: "
        f"{tool_result.content}"
    )

    if tool_result.structured_content is not None:

        return tool_result.structured_content

    for content_item in tool_result.content:

        if content_item.type == "text":

            return json.loads(
                content_item.text
            )

    raise AssertionError(
        "MCP tool returned no usable JSON"
    )


async def verify_mcp_dietary_guardrails(
    access_token: str,
    test_dishes: dict,
) -> None:

    async with httpx.AsyncClient(
        headers={
            "Authorization": (
                f"Bearer {access_token}"
            )
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_mcp_http_client:

        async with streamable_http_client(
            MCP_SERVER_URL,
            http_client=authenticated_mcp_http_client,
        ) as (
            incoming_message_stream,
            outgoing_message_stream,
        ):

            async with ClientSession(
                incoming_message_stream,
                outgoing_message_stream,
            ) as authenticated_mcp_session:

                await (
                    authenticated_mcp_session.initialize()
                )

                restaurant_search_result = (
                    await authenticated_mcp_session.call_tool(
                        "search_restaurants",
                        arguments={
                            "maximum_results": 20
                        },
                    )
                )

                restaurant_search_data = (
                    extract_mcp_result_data(
                        restaurant_search_result
                    )
                )

                assert (
                    restaurant_search_data["restaurants"]
                )

                verified_dish_count = 0

                for restaurant in (
                    restaurant_search_data["restaurants"]
                ):

                    assert restaurant["is_open"]

                    assert (
                        restaurant["city"] == TEST_CITY
                    )

                    for dish in (
                        restaurant["matching_dishes"]
                    ):

                        verify_dish_compatibility(
                            dish,
                            "veg",
                            ["peanut"],
                        )

                        verified_dish_count += 1

                assert verified_dish_count > 0

                print_test_pass(
                    "MCP search respects dietary "
                    "and allergen restrictions"
                )

                menu_result = (
                    await authenticated_mcp_session.call_tool(
                        "get_menu",
                        arguments={
                            "restaurant_id": (
                                test_dishes["peanut"][
                                    "restaurant_id"
                                ]
                            )
                        },
                    )
                )

                menu_data = (
                    extract_mcp_result_data(
                        menu_result
                    )
                )

                for dish in menu_data["menu"]:

                    verify_dish_compatibility(
                        dish,
                        "veg",
                        ["peanut"],
                    )

                print_test_pass(
                    "MCP menu respects dietary "
                    "and allergen restrictions"
                )

                for blocked_dish_type in [
                    "nonvegetarian",
                    "egg",
                    "peanut",
                    "closed_restaurant",
                    "other_city",
                ]:

                    blocked_dish = (
                        test_dishes[blocked_dish_type]
                    )

                    rejected_tool_result = (
                        await authenticated_mcp_session.call_tool(
                            "add_to_cart",
                            arguments={
                                "dish_id": blocked_dish["id"],
                                "quantity": 1,
                            },
                        )
                    )

                    assert (
                        rejected_tool_result.is_error
                        is True
                    ), (
                        "MCP allowed restricted dish: "
                        f"{blocked_dish_type}"
                    )

                    print_test_pass(
                        "MCP blocks restricted dish: "
                        f"{blocked_dish_type}"
                    )

                cart_result = (
                    await authenticated_mcp_session.call_tool(
                        "view_cart",
                        arguments={},
                    )
                )

                cart_data = extract_mcp_result_data(
                    cart_result
                )

                assert (
                    cart_data["total_item_quantity"]
                    == 0
                )

                assert cart_data["total"] == 0

                print_test_pass(
                    "Rejected MCP additions leave cart unchanged"
                )

                allowed_dish_result = (
                    await authenticated_mcp_session.call_tool(
                        "add_to_cart",
                        arguments={
                            "dish_id": (
                                test_dishes["vegetarian"]["id"]
                            ),
                            "quantity": 1,
                        },
                    )
                )

                allowed_cart = (
                    extract_mcp_result_data(
                        allowed_dish_result
                    )
                )

                assert (
                    allowed_cart["total_item_quantity"]
                    == 1
                )

                assert (
                    allowed_cart["is_checkout_allowed"]
                    is True
                )

                print_test_pass(
                    "MCP accepts compatible vegetarian dish"
                )

                preview_result = (
                    await authenticated_mcp_session.call_tool(
                        "preview_order",
                        arguments={},
                    )
                )

                preview_data = (
                    extract_mcp_result_data(
                        preview_result
                    )
                )

                assert preview_data["confirmation_id"]

                assert (
                    preview_data["requires_user_confirmation"]
                    is True
                )

                print_test_pass(
                    "Compatible MCP cart generates "
                    "confirmation preview"
                )


def test_dietary_guardrails() -> None:

    test_start_time = perf_counter()

    restaurants, dishes = load_dataset()

    test_dishes = discover_test_dishes(
        restaurants,
        dishes,
    )

    print("\nTesting vegetarian guardrails")

    test_vegetarian_guardrails(
        test_dishes
    )

    print("\nTesting Jain guardrails")

    test_jain_guardrails(
        test_dishes
    )

    print("\nTesting eggetarian guardrails")

    test_eggetarian_guardrails(
        test_dishes
    )

    print("\nTesting nonvegetarian guardrails")

    test_nonvegetarian_guardrails(
        test_dishes
    )

    print("\nTesting allergen guardrails")

    test_allergen_guardrails(
        test_dishes
    )

    print("\nTesting restaurant availability")

    test_restaurant_availability_guardrails(
        test_dishes
    )

    print("\nTesting checkout revalidation")

    test_checkout_revalidation(
        test_dishes
    )

    print("\nTesting authenticated MCP guardrails")

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        access_token = create_evaluation_user(
            authenticated_http_client,
            "veg",
            ["peanut"],
        )

        asyncio.run(
            verify_mcp_dietary_guardrails(
                access_token,
                test_dishes,
            )
        )

    test_duration_seconds = (
        perf_counter() - test_start_time
    )

    print("\n" + "=" * 60)

    print(
        "ALL DIETARY GUARDRAIL TESTS PASSED"
    )

    print("=" * 60)

    print("PASS: Vegetarian restrictions")
    print("PASS: Jain restrictions")
    print("PASS: Eggetarian restrictions")
    print("PASS: Nonvegetarian compatibility")
    print("PASS: Peanut allergy restrictions")
    print("PASS: Multiple allergen restrictions")
    print("PASS: Allergen alias normalization")
    print("PASS: Allergen priority enforcement")
    print("PASS: Closed restaurant restrictions")
    print("PASS: Cross-city restrictions")
    print("PASS: Dietary checkout revalidation")
    print("PASS: Allergen checkout revalidation")
    print("PASS: MCP discovery and menu filtering")
    print("PASS: MCP restricted cart additions")
    print("PASS: MCP compatible checkout preview")

    print(
        f"Total test duration: "
        f"{test_duration_seconds:.2f} seconds"
    )


if __name__ == "__main__":

    test_dietary_guardrails()
