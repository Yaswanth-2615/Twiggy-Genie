
from decimal import Decimal

import pytest

from backend.app.agent.conversation_store import (
    ConversationPreferences,
)

from backend.app.agent.conversation_preferences import (
    extract_requested_budget,
    extract_temporary_dietary_preference,
    extract_additional_allergens,
    combine_dietary_preferences,
    update_conversation_preferences,
    build_effective_customer_preferences,
    validate_dish_against_preferences,
    validate_cart_budget,
)


@pytest.mark.parametrize(
    "customer_message, expected_budget",
    [
        ("Find food under 300", Decimal("300")),
        ("My budget is 500 rupees", Decimal("500")),
        ("Within ₹750", Decimal("750")),
        ("Budget of Rs. 1,500", Decimal("1500")),
        ("Increase my budget to 900", Decimal("900")),
        ("Change budget to 1200", Decimal("1200")),
        ("Under INR 250.50", Decimal("250.50")),
        ("Arrives within 30 minutes", None),
        ("Delivery under 20 mins", None),
        ("Add two biryanis", None),
        ("Under 300 within 30 minutes", Decimal("300")),
    ],
)
def test_budget_extraction(
    customer_message,
    expected_budget,
):

    assert (
        extract_requested_budget(customer_message)
        == expected_budget
    )


@pytest.mark.parametrize(
    "customer_message, expected_diet",
    [
        ("Find vegetarian food", "veg"),
        ("Only Jain food", "jain"),
        ("I am vegetarian", "veg"),
        ("I am Jain", "jain"),
        ("Eggetarian options please", "eggetarian"),
        ("Find pure veg restaurants", "veg"),
        ("Show me biryani", None),
    ],
)
def test_dietary_preference_extraction(
    customer_message,
    expected_diet,
):

    assert (
        extract_temporary_dietary_preference(
            customer_message
        )
        == expected_diet
    )


@pytest.mark.parametrize(
    "customer_message, expected_allergens",
    [
        ("No peanuts", {"peanut"}),
        ("Without groundnuts", {"peanut"}),
        ("Avoid peanuts and tree nuts", {
            "peanut",
            "tree_nut",
        }),
        ("I am allergic to peanuts", {"peanut"}),
        ("Gluten-free food", {"gluten"}),
        ("No dairy, soy and eggs", {
            "dairy",
            "soy",
            "egg",
        }),
        ("Show me dosa", set()),
    ],
)
def test_allergen_extraction(
    customer_message,
    expected_allergens,
):

    assert (
        extract_additional_allergens(
            customer_message
        )
        == expected_allergens
    )


@pytest.mark.parametrize(
    "saved_diet, temporary_diet, expected_diet",
    [
        ("veg", "nonveg", "veg"),
        ("veg", "eggetarian", "veg"),
        ("veg", "jain", "jain"),
        ("jain", "veg", "jain"),
        ("jain", "nonveg", "jain"),
        ("nonveg", "veg", "veg"),
        ("nonveg", "eggetarian", "eggetarian"),
        ("eggetarian", "veg", "veg"),
        ("nonveg", None, "nonveg"),
    ],
)
def test_dietary_restrictions_cannot_be_weakened(
    saved_diet,
    temporary_diet,
    expected_diet,
):

    assert (
        combine_dietary_preferences(
            saved_diet,
            temporary_diet,
        )
        == expected_diet
    )


def test_budget_persists_across_messages():

    conversation_preferences = (
        ConversationPreferences()
    )

    update_conversation_preferences(
        conversation_preferences,
        "Find vegetarian food under 300",
    )

    update_conversation_preferences(
        conversation_preferences,
        "Add two biryanis",
    )

    assert (
        conversation_preferences.requested_budget
        == Decimal("300")
    )

    update_conversation_preferences(
        conversation_preferences,
        "Increase my budget to 600",
    )

    assert (
        conversation_preferences.requested_budget
        == Decimal("600")
    )


def test_additional_allergens_persist():

    conversation_preferences = (
        ConversationPreferences()
    )

    update_conversation_preferences(
        conversation_preferences,
        "No peanuts",
    )

    update_conversation_preferences(
        conversation_preferences,
        "Avoid tree nuts",
    )

    update_conversation_preferences(
        conversation_preferences,
        "Show me some biryani",
    )

    assert (
        conversation_preferences
        .additional_allergen_restrictions
        == {"peanut", "tree_nut"}
    )


def test_effective_customer_preferences():

    user_profile = {
        "city": "Hyderabad",
        "diet": "veg",
        "allergens": ["peanuts"],
        "budget": 500,
    }

    conversation_preferences = (
        ConversationPreferences()
    )

    update_conversation_preferences(
        conversation_preferences,
        "Only Jain food under 300 without tree nuts",
    )

    effective_customer_preferences = (
        build_effective_customer_preferences(
            user_profile,
            conversation_preferences,
        )
    )

    assert (
        effective_customer_preferences["diet"]
        == "jain"
    )

    assert (
        effective_customer_preferences["allergens"]
        == ["peanut", "tree_nut"]
    )

    assert (
        effective_customer_preferences["requested_budget"]
        == Decimal("300")
    )

    assert user_profile["diet"] == "veg"

    assert user_profile["allergens"] == ["peanuts"]


def test_temporary_diet_cannot_be_weakened():

    conversation_preferences = (
        ConversationPreferences()
    )

    update_conversation_preferences(
        conversation_preferences,
        "Only Jain food",
    )

    update_conversation_preferences(
        conversation_preferences,
        "Show me vegetarian food",
    )

    assert (
        conversation_preferences
        .temporary_dietary_preference
        == "jain"
    )


def test_compatible_dish_validation():

    dish = {
        "name": "Medu Vada",
        "veg_type": "veg",
        "jain_friendly": True,
        "allergens": [],
    }

    effective_customer_preferences = {
        "diet": "jain",
        "allergens": ["peanut"],
    }

    assert not validate_dish_against_preferences(
        dish,
        effective_customer_preferences,
    )


def test_incompatible_dish_validation():

    dish = {
        "name": "Mutton Biryani",
        "veg_type": "nonveg",
        "jain_friendly": False,
        "allergens": ["peanut"],
    }

    effective_customer_preferences = {
        "diet": "veg",
        "allergens": ["groundnuts"],
    }

    validation_errors = (
        validate_dish_against_preferences(
            dish,
            effective_customer_preferences,
        )
    )

    assert len(validation_errors) == 2


def test_missing_allergen_metadata_is_rejected():

    dish = {
        "name": "Unknown dish",
        "veg_type": "veg",
    }

    effective_customer_preferences = {
        "diet": "veg",
        "allergens": ["peanut"],
    }

    assert validate_dish_against_preferences(
        dish,
        effective_customer_preferences,
    )


def test_unverified_jain_dish_is_rejected():

    dish = {
        "name": "Paneer Biryani",
        "veg_type": "veg",
        "allergens": [],
    }

    effective_customer_preferences = {
        "diet": "jain",
        "allergens": [],
    }

    assert validate_dish_against_preferences(
        dish,
        effective_customer_preferences,
    )


@pytest.mark.parametrize(
    "cart_total, requested_budget, expected_error",
    [
        (228, Decimal("300"), False),
        (300, Decimal("300"), False),
        (456, Decimal("300"), True),
        (2280, Decimal("2000"), True),
        (500, None, False),
    ],
)
def test_cart_budget_validation(
    cart_total,
    requested_budget,
    expected_error,
):

    validation_errors = validate_cart_budget(
        {"total": cart_total},
        {"requested_budget": requested_budget},
    )

    assert bool(validation_errors) == expected_error
