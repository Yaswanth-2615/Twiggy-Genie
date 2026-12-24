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
    normalized_query = re.sub(r"^(?:(?:please|hey genie)\s+)*(?:(?:book|order|get|find|show me|search for|i want to eat|i want|i would like)\s+)(?:(?:me|some|a|an|the)\s+)*", "", normalized_query)
    normalized_query = re.sub(r"\s+(?:near me|nearby|please)$", "", normalized_query).strip(" .!?")
    if normalized_query in GENERIC_FOOD_WORDS:
        return None, minimum_spice_level
    if re.fullmatch(r"(?:very spicy|spicy)(?: (?:food|foods|dish|dishes|meal|meals|options|something))?", normalized_query):
        inferred_spice_level = 4 if normalized_query.startswith("very ") else 3
        return None, minimum_spice_level if minimum_spice_level is not None else inferred_spice_level
    return normalized_query or None, minimum_spice_level
