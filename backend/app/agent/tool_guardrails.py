from copy import deepcopy
from decimal import Decimal

from backend.app.database import SessionLocal

from backend.app.models import Dish, Restaurant

from backend.app.agent.conversation_preferences import (
    validate_dish_against_preferences,
    validate_cart_budget,
)


CART_MUTATION_TOOLS = {
    "add_to_cart",
    "update_cart_item",
}

MAXIMUM_DISH_QUANTITY = 50


def build_guardrail_failure(
    validation_errors: list[str],
) -> dict:

    return {
        "success": False,
        "error": " ".join(validation_errors),
        "validation_errors": validation_errors,
    }


def load_authoritative_dish(
    dish_id: str,
) -> dict | None:

    with SessionLocal() as database_session:

        selected_dish = database_session.get(
            Dish,
            dish_id,
        )

        if selected_dish is None:
            return None

        selected_restaurant = database_session.get(
            Restaurant,
            selected_dish.restaurant_id,
        )

        if selected_restaurant is None:
            return None

        return {
            "id": selected_dish.id,
            "restaurant_id": selected_dish.restaurant_id,
            "name": selected_dish.name,
            "veg_type": selected_dish.veg_type,
            "jain_friendly": selected_dish.jain_friendly,
            "allergens": selected_dish.allergens,
            "price": Decimal(str(selected_dish.price)),
            "city": selected_restaurant.city,
            "is_open": selected_restaurant.is_open,
        }


def validate_authoritative_dish(
    dish_information: dict | None,
    effective_customer_preferences: dict,
) -> list[str]:

    if dish_information is None:

        return [
            "The selected dish could not be verified."
        ]

    validation_errors = []

    if (
        dish_information["city"]
        != effective_customer_preferences["city"]
    ):

        validation_errors.append(
            "The selected restaurant is outside "
            "your delivery city."
        )

    if not dish_information["is_open"]:

        validation_errors.append(
            "The selected restaurant is currently closed."
        )

    validation_errors.extend(
        validate_dish_against_preferences(
            dish_information,
            effective_customer_preferences,
        )
    )

    return validation_errors


def validate_cart_preferences(
    customer_cart: dict,
    effective_customer_preferences: dict,
) -> list[str]:

    validation_errors = list(
        customer_cart.get("validation_errors", [])
    )

    cart_items = customer_cart.get("items", [])

    if not cart_items:

        validation_errors.append(
            "Your shopping cart is empty."
        )

    for cart_item in cart_items:

        authoritative_dish = load_authoritative_dish(
            cart_item["dish_id"]
        )

        validation_errors.extend(
            validate_authoritative_dish(
                authoritative_dish,
                effective_customer_preferences,
            )
        )

    validation_errors.extend(
        validate_cart_budget(
            customer_cart,
            effective_customer_preferences,
        )
    )

    if (
        cart_items
        and not customer_cart.get(
            "is_checkout_allowed",
            False,
        )
        and not validation_errors
    ):

        validation_errors.append(
            "Your cart is not eligible for checkout."
        )

    return list(dict.fromkeys(validation_errors))


def validate_cart_mutation(
    tool_name: str,
    tool_arguments: dict,
    customer_cart: dict,
    effective_customer_preferences: dict,
) -> list[str]:

    if tool_name not in CART_MUTATION_TOOLS:

        return [
            "Unsupported cart mutation operation."
        ]

    dish_id = tool_arguments.get("dish_id")

    if not isinstance(dish_id, str) or not dish_id:

        return [
            "A valid dish identifier is required."
        ]

    requested_quantity = tool_arguments.get(
        "quantity",
        1 if tool_name == "add_to_cart" else None,
    )

    if (
        type(requested_quantity) is not int
        or requested_quantity < 1
        or requested_quantity > MAXIMUM_DISH_QUANTITY
    ):

        return [
            "Quantity must be an integer between "
            "1 and 50."
        ]

    existing_cart_item = next(
        (
            cart_item
            for cart_item in customer_cart["items"]
            if cart_item["dish_id"] == dish_id
        ),
        None,
    )

    existing_quantity = (
        existing_cart_item["quantity"]
        if existing_cart_item is not None
        else 0
    )

    if tool_name == "add_to_cart":

        resulting_quantity = (
            existing_quantity + requested_quantity
        )

    else:

        if existing_cart_item is None:

            return [
                "The selected dish is not in your cart."
            ]

        resulting_quantity = requested_quantity

    if resulting_quantity > MAXIMUM_DISH_QUANTITY:

        return [
            "The resulting quantity exceeds "
            "the maximum allowed quantity of 50."
        ]

    # Reducing an existing quantity must remain
    # possible even when the cart violates a
    # newly introduced restriction.

    if (
        tool_name == "update_cart_item"
        and resulting_quantity < existing_quantity
    ):

        return []

    authoritative_dish = load_authoritative_dish(
        dish_id
    )

    validation_errors = validate_authoritative_dish(
        authoritative_dish,
        effective_customer_preferences,
    )

    if validation_errors:

        return validation_errors

    # Enforce the existing single-restaurant
    # shopping cart policy.

    existing_restaurant_ids = {
        cart_item["restaurant_id"]
        for cart_item in customer_cart["items"]
    }

    if (
        existing_restaurant_ids
        and authoritative_dish["restaurant_id"]
        not in existing_restaurant_ids
    ):

        return [
            "Your cart contains food from another "
            "restaurant. Remove those items first."
        ]

    # Calculate the projected total using Decimal
    # rather than floating-point arithmetic.

    current_cart_total = Decimal(
        str(customer_cart["total"])
    )

    selected_dish_price = Decimal(
        str(authoritative_dish["price"])
    )

    existing_item_total = (
        Decimal(str(existing_cart_item["item_total"]))
        if existing_cart_item is not None
        else Decimal("0.00")
    )

    projected_item_total = (
        selected_dish_price * resulting_quantity
    )

    projected_cart_total = (
        current_cart_total
        - existing_item_total
        + projected_item_total
    )

    return validate_cart_budget(
        {
            "total": projected_cart_total,
        },
        effective_customer_preferences,
    )


def is_discovery_dish_compatible(
    dish_information: dict,
    effective_customer_preferences: dict,
) -> bool:

    if validate_dish_against_preferences(
        dish_information,
        effective_customer_preferences,
    ):

        return False

    requested_budget = (
        effective_customer_preferences["requested_budget"]
    )

    if requested_budget is not None:

        dish_price = dish_information.get("price")

        if dish_price is None:

            return False

        if Decimal(str(dish_price)) > requested_budget:

            return False

    return True


def filter_discovery_tool_result(
    tool_name: str,
    tool_result: dict,
    effective_customer_preferences: dict,
) -> dict:

    if not tool_result.get("success"):

        return tool_result

    if tool_name not in {
        "search_restaurants",
        "get_menu",
    }:

        return tool_result

    filtered_tool_result = deepcopy(
        tool_result
    )

    result_information = filtered_tool_result["data"]

    if tool_name == "get_menu":

        compatible_menu_items = [
            dish_information
            for dish_information in (
                result_information.get("menu", [])
            )
            if is_discovery_dish_compatible(
                dish_information,
                effective_customer_preferences,
            )
        ]

        result_information["menu"] = (
            compatible_menu_items
        )

        result_information["total_dishes"] = len(
            compatible_menu_items
        )

        return filtered_tool_result

    compatible_restaurants = []

    for restaurant_information in (
        result_information.get("restaurants", [])
    ):

        # Restaurant descriptions are untrusted
        # and unnecessary for tool reasoning.

        restaurant_information.pop(
            "description",
            None,
        )

        if not restaurant_information.get(
            "is_open",
            False,
        ):

            continue

        compatible_dishes = [
            dish_information
            for dish_information in (
                restaurant_information.get(
                    "matching_dishes",
                    [],
                )
            )
            if is_discovery_dish_compatible(
                dish_information,
                effective_customer_preferences,
            )
        ]

        if not compatible_dishes:

            continue

        restaurant_information["matching_dishes"] = (
            compatible_dishes
        )

        restaurant_information["matching_dish_count"] = (
            len(compatible_dishes)
        )

        restaurant_information["eta_minutes"] = min(
            dish_information["eta_minutes"]
            for dish_information in compatible_dishes
        )

        compatible_restaurants.append(
            restaurant_information
        )

    result_information["restaurants"] = (
        compatible_restaurants
    )

    result_information["total"] = len(
        compatible_restaurants
    )

    return filtered_tool_result


async def execute_guarded_tool(
    mcp_client_session,
    tool_name: str,
    tool_arguments: dict,
    tool_execution_traces: list,
    effective_customer_preferences: dict,
    execute_traced_tool,
    event_callback=None,
) -> dict:

    # Sensitive transaction tools are reserved
    # for the trusted confirmation controllers.

    if tool_name in {
        "place_order",
        "cancel_order",
    }:

        return build_guardrail_failure([
            "This operation requires explicit "
            "customer confirmation."
        ])

    guarded_tool_arguments = dict(
        tool_arguments
    )

    # Narrow restaurant discovery using the
    # retained conversational budget.

    if tool_name == "search_restaurants":

        requested_budget = (
            effective_customer_preferences[
                "requested_budget"
            ]
        )

        if requested_budget is not None:

            maximum_dish_price = (
                guarded_tool_arguments.get(
                    "maximum_dish_price"
                )
            )

            if maximum_dish_price is None:

                guarded_tool_arguments[
                    "maximum_dish_price"
                ] = float(requested_budget)

            else:

                guarded_tool_arguments[
                    "maximum_dish_price"
                ] = float(
                    min(
                        Decimal(str(maximum_dish_price)),
                        requested_budget,
                    )
                )

    # Validate cart mutations and checkout
    # against the latest authenticated cart.

    if (
        tool_name in CART_MUTATION_TOOLS
        or tool_name == "preview_order"
    ):

        current_cart_result = await execute_traced_tool(
            mcp_client_session,
            "view_cart",
            {},
            tool_execution_traces,
            event_callback,
        )

        if not current_cart_result["success"]:

            return build_guardrail_failure([
                "Your current cart could not be verified."
            ])

        customer_cart = current_cart_result["data"]

        if tool_name in CART_MUTATION_TOOLS:

            validation_errors = validate_cart_mutation(
                tool_name,
                guarded_tool_arguments,
                customer_cart,
                effective_customer_preferences,
            )

        else:

            validation_errors = validate_cart_preferences(
                customer_cart,
                effective_customer_preferences,
            )

        if validation_errors:

            return build_guardrail_failure(
                validation_errors
            )

    if tool_name in CART_MUTATION_TOOLS:
        validated_cart_version = customer_cart.get("cart_version")
        if type(validated_cart_version) is not int or validated_cart_version < 1:
            return build_guardrail_failure([
                "Your cart version could not be verified."
            ])
        guarded_tool_arguments["expected_cart_version"] = validated_cart_version

    tool_result = await execute_traced_tool(
        mcp_client_session,
        tool_name,
        guarded_tool_arguments,
        tool_execution_traces,
        event_callback,
    )

    if not tool_result["success"]:

        return tool_result

    if tool_name in {
        "search_restaurants",
        "get_menu",
    }:

        return filter_discovery_tool_result(
            tool_name,
            tool_result,
            effective_customer_preferences,
        )

    # Validate the actual preview snapshot again.
    # Never expose an invalid preview for approval.

    if tool_name == "preview_order":

        preview_cart = tool_result["data"]["cart"]

        validation_errors = validate_cart_preferences(
            preview_cart,
            effective_customer_preferences,
        )

        if validation_errors:

            return build_guardrail_failure(
                validation_errors
            )

    return tool_result
