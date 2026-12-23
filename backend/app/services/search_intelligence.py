"""Conservative normalization of generic discovery keywords."""
import re

# Only exact generic phrases are removed. Named dishes, cuisines, negations,
# and other constraints remain untouched.
GENERIC_FOOD_WORDS = {"food", "foods", "dish", "dishes", "meal", "meals", "options", "something"}


def normalize_search_query(search_query, minimum_spice_level):
    """Translate generic spicy-food queries into structured spice filters."""
    if not search_query:
        return search_query, minimum_spice_level
    normalized_query = " ".join(search_query.casefold().split())
    if normalized_query in GENERIC_FOOD_WORDS:
        return None, minimum_spice_level
    if re.fullmatch(r"(?:very spicy|spicy)(?: (?:food|foods|dish|dishes|meal|meals|options|something))?", normalized_query):
        inferred_spice_level = 4 if normalized_query.startswith("very ") else 3
        return None, minimum_spice_level if minimum_spice_level is not None else inferred_spice_level
    return search_query, minimum_spice_level
