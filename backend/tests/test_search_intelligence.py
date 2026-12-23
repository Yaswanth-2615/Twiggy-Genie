import unittest
from backend.app.services.search_intelligence import normalize_search_query


class SearchIntelligenceTests(unittest.TestCase):
    def test_generic_food(self):
        self.assertEqual(normalize_search_query("food", None), (None, None))

    def test_spicy_food(self):
        self.assertEqual(normalize_search_query("Spicy food", None), (None, 3))

    def test_very_spicy(self):
        self.assertEqual(normalize_search_query("very spicy dishes", None), (None, 4))

    def test_stricter_spice_preserved(self):
        self.assertEqual(normalize_search_query("spicy", 5), (None, 5))

    def test_named_dish_preserved(self):
        self.assertEqual(normalize_search_query("spicy biryani", 3), ("spicy biryani", 3))

    def test_dietary_words_preserved(self):
        self.assertEqual(normalize_search_query("vegetarian food", None), ("vegetarian food", None))

    def test_negation_preserved(self):
        self.assertEqual(normalize_search_query("not spicy", None), ("not spicy", None))

    def test_missing_query(self):
        self.assertEqual(normalize_search_query(None, 2), (None, 2))

    def test_explicit_spice_preserved(self):
        self.assertEqual(normalize_search_query("spicy food", 2), (None, 2))
