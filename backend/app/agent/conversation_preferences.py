
import re

from decimal import Decimal

from backend.app.agent.conversation_store import (
    ConversationPreferences,
)


DIETARY_ALLOWED_TYPES = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg", "eggetarian"},
    "nonveg": {"veg", "egg", "eggetarian", "nonveg"},
}


ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "milk": "dairy",
    "dairy": "dairy",
    "egg": "egg",
    "eggs": "egg",
    "gluten": "gluten",
    "wheat": "wheat",
    "soy": "soy",
    "soya": "soy",
    "sesame": "sesame",
    "fish": "fish",
    "shellfish": "shellfish",
}


BUDGET_PATTERNS = [
    (
        r"\b(?:under|below|within|maximum|at most|"
        r"up to|less than|budget(?:\s+of)?)"
        r"\s*(?:is\s+|of\s+|:\s*)?"
        r"(?:₹|rs\.?|inr)?\s*"
        r"(\d+(?:,\d{3})*(?:\.\d{1,2})?)"
        r"(?!\d|[,.]\d)"
    ),
    (
        r"\b(?:increase|raise|change|set|reduce|lower)"
        r"\s+(?:my\s+|the\s+)?budget\s+to\s*"
        r"(?:₹|rs\.?|inr)?\s*"
        r"(\d+(?:,\d{3})*(?:\.\d{1,2})?)"
        r"(?!\d|[,.]\d)"
    ),
    (
        r"(?:₹|rs\.?|inr)\s*"
        r"(\d+(?:,\d{3})*(?:\.\d{1,2})?)"
        r"\s+(?:budget|maximum|limit)\b"
    ),
]


DIETARY_RESTRICTION_PATTERNS = {
    "jain": [
        r"\bjain\s+(?:food|meal|dishes|only|biryani|dosa|options|restaurants)\b",
        r"\b(?:only|strictly)\s+jain\b",
        r"\b(?:i\s+am|i'm)\s+jain\b",
    ],
    "veg": [
        r"\b(?:only|strictly|pure)\s+(?:veg|vegetarian)\b",
        r"\b(?:veg|vegetarian)\s+(?:food|meal|dishes|only|biryani|dosa|options|restaurants)\b",
        r"\b(?:i\s+am|i'm)\s+(?:veg|vegetarian)\b",
        r"\bno\s+(?:meat|nonveg|non-veg)\b",
    ],
    "eggetarian": [
        r"\beggetarian\b",
        r"\bvegetarian\s+and\s+egg\b",
    ],
}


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


def extract_requested_budget(
    customer_message: str,
) -> Decimal | None:

    matching_budgets = []

    for budget_pattern in BUDGET_PATTERNS:

        for budget_match in re.finditer(
            budget_pattern,
            customer_message,
            flags=re.IGNORECASE,
        ):

            requested_budget = Decimal(
                budget_match.group(1).replace(",", "")
            )

            # Do not interpret a delivery-time limit
            # or item quantity as a monetary budget.

            following_text = customer_message[
                budget_match.end():
            ].strip().casefold()

            if re.match(
                r"^(?:minutes?|mins?|hours?|hrs?|"
                r"seconds?|items?|people|persons?)\b",
                following_text,
            ):
                continue

            if requested_budget > 0:

                matching_budgets.append(
                    (
                        budget_match.start(),
                        requested_budget,
                    )
                )

    if not matching_budgets:

        return None

    matching_budgets.sort(
        key=lambda matching_budget: matching_budget[0]
    )

    # When multiple budgets are mentioned,
    # use the most recently stated amount.

    return matching_budgets[-1][1]


def extract_temporary_dietary_preference(
    customer_message: str,
) -> str | None:

    normalized_customer_message = (
        customer_message.casefold()
    )

    # Check stricter dietary restrictions first.

    for dietary_preference in [
        "jain",
        "veg",
        "eggetarian",
    ]:

        dietary_patterns = (
            DIETARY_RESTRICTION_PATTERNS[
                dietary_preference
            ]
        )

        for dietary_pattern in dietary_patterns:

            if re.search(
                dietary_pattern,
                normalized_customer_message,
            ):

                return dietary_preference

    return None


def extract_additional_allergens(
    customer_message: str,
) -> set[str]:

    normalized_customer_message = (
        customer_message.casefold()
    )

    additional_allergens = set()

    allergen_names = sorted(
        ALLERGEN_ALIASES,
        key=len,
        reverse=True,
    )

    allergen_name_pattern = "|".join(
        re.escape(allergen_name)
        for allergen_name in allergen_names
    )

    allergen_list_pattern = (
        rf"(?:{allergen_name_pattern})\b"
        rf"(?:\s*(?:,|and\b|or\b)\s*"
        rf"(?:{allergen_name_pattern})\b)*"
    )

    restriction_patterns = [
        (
            r"\b(?:no|without|avoid|exclude|"
            r"allergic\s+to|allergy\s+to)"
            r"\s+"
            rf"({allergen_list_pattern})"
        ),
        (
            rf"\b({allergen_name_pattern})"
            r"[\s-]+free\b"
        ),
    ]

    for restriction_pattern in restriction_patterns:

        for restriction_match in re.finditer(
            restriction_pattern,
            normalized_customer_message,
        ):

            matched_allergen_text = (
                restriction_match.group(1)
            )

            matched_allergen_names = re.split(
                r"\s*(?:,|\band\b|\bor\b)\s*",
                matched_allergen_text,
            )

            for matched_allergen_name in (
                matched_allergen_names
            ):

                normalized_allergen = normalize_allergen(
                    matched_allergen_name
                )

                if normalized_allergen:

                    additional_allergens.add(
                        normalized_allergen
                    )

    return additional_allergens


def combine_dietary_preferences(
    saved_dietary_preference: str,
    temporary_dietary_preference: str | None,
) -> str:

    if saved_dietary_preference not in (
        DIETARY_ALLOWED_TYPES
    ):

        raise ValueError(
            "Unsupported saved dietary preference"
        )

    if temporary_dietary_preference is None:

        return saved_dietary_preference

    if temporary_dietary_preference not in (
        DIETARY_ALLOWED_TYPES
    ):

        raise ValueError(
            "Unsupported temporary dietary preference"
        )

    # Jain restrictions are stricter than
    # ordinary vegetarian restrictions.

    if "jain" in {
        saved_dietary_preference,
        temporary_dietary_preference,
    }:

        return "jain"

    saved_allowed_types = DIETARY_ALLOWED_TYPES[
        saved_dietary_preference
    ]

    temporary_allowed_types = DIETARY_ALLOWED_TYPES[
        temporary_dietary_preference
    ]

    combined_allowed_types = (
        saved_allowed_types
        & temporary_allowed_types
    )

    if combined_allowed_types == {"veg"}:

        return "veg"

    if combined_allowed_types == (
        DIETARY_ALLOWED_TYPES["eggetarian"]
    ):

        return "eggetarian"

    return "nonveg"


def update_conversation_preferences(
    conversation_preferences: ConversationPreferences,
    customer_message: str,
) -> None:

    requested_budget = extract_requested_budget(
        customer_message
    )

    if requested_budget is not None:

        conversation_preferences.requested_budget = (
            requested_budget
        )

    temporary_dietary_preference = (
        extract_temporary_dietary_preference(
            customer_message
        )
    )

    if temporary_dietary_preference is not None:

        existing_temporary_preference = (
            conversation_preferences
            .temporary_dietary_preference
        )

        if existing_temporary_preference is None:

            conversation_preferences.temporary_dietary_preference = (
                temporary_dietary_preference
            )

        else:

            conversation_preferences.temporary_dietary_preference = (
                combine_dietary_preferences(
                    existing_temporary_preference,
                    temporary_dietary_preference,
                )
            )

    additional_allergens = extract_additional_allergens(
        customer_message
    )

    conversation_preferences.additional_allergen_restrictions.update(
        additional_allergens
    )


def build_effective_customer_preferences(
    user_profile: dict,
    conversation_preferences: ConversationPreferences,
) -> dict:

    effective_dietary_preference = (
        combine_dietary_preferences(
            user_profile["diet"],
            conversation_preferences
            .temporary_dietary_preference,
        )
    )

    saved_allergen_restrictions = {
        normalize_allergen(allergen_name)
        for allergen_name in user_profile["allergens"]
    }

    additional_allergen_restrictions = {
        normalize_allergen(allergen_name)
        for allergen_name in (
            conversation_preferences
            .additional_allergen_restrictions
        )
    }

    effective_allergen_restrictions = (
        saved_allergen_restrictions
        | additional_allergen_restrictions
    )

    return {
        "city": user_profile["city"],
        "diet": effective_dietary_preference,
        "allergens": sorted(
            effective_allergen_restrictions
        ),
        "default_budget": user_profile["budget"],
        "requested_budget": (
            conversation_preferences.requested_budget
        ),
    }


def validate_dish_against_preferences(
    dish: dict,
    effective_customer_preferences: dict,
) -> list[str]:

    validation_errors = []

    dish_name = dish.get(
        "name",
        dish.get("dish_name", "Selected dish"),
    )

    dish_dietary_type = dish.get(
        "veg_type",
        dish.get("dietary_type"),
    )

    effective_dietary_preference = (
        effective_customer_preferences["diet"]
    )

    allowed_dietary_types = DIETARY_ALLOWED_TYPES[
        effective_dietary_preference
    ]

    if dish_dietary_type not in allowed_dietary_types:

        validation_errors.append(
            f"{dish_name} conflicts with the "
            f"{effective_dietary_preference} restriction"
        )

    if effective_dietary_preference == "jain":

        if dish.get("jain_friendly") is not True:

            validation_errors.append(
                f"{dish_name} is not verified "
                "as Jain-friendly"
            )

    restricted_allergens = {
        normalize_allergen(allergen_name)
        for allergen_name in (
            effective_customer_preferences["allergens"]
        )
    }

    dish_allergens = dish.get("allergens")

    if not isinstance(dish_allergens, list):

        validation_errors.append(
            f"Allergen metadata is unavailable "
            f"for {dish_name}"
        )

        return validation_errors

    normalized_dish_allergens = {
        normalize_allergen(allergen_name)
        for allergen_name in dish_allergens
    }

    conflicting_allergens = (
        restricted_allergens
        & normalized_dish_allergens
    )

    if conflicting_allergens:

        validation_errors.append(
            f"{dish_name} contains restricted allergens: "
            + ", ".join(sorted(conflicting_allergens))
        )

    return validation_errors


def validate_cart_budget(
    customer_cart: dict,
    effective_customer_preferences: dict,
) -> list[str]:

    requested_budget = (
        effective_customer_preferences["requested_budget"]
    )

    if requested_budget is None:

        return []

    cart_total = Decimal(
        str(customer_cart["total"])
    )

    if cart_total > requested_budget:

        return [
            f"Cart total ₹{cart_total:.2f} exceeds "
            f"the requested budget of "
            f"₹{requested_budget:.2f}"
        ]

    return []
