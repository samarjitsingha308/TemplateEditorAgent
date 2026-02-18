import unittest

from structured_extractor import extract_structured_data


class StructuredExtractorTests(unittest.TestCase):
    def test_explicit_key_value_and_nested_fields(self) -> None:
        schema = {
            "project_name": None,
            "project_owner": None,
            "timeline": {
                "start_date": None,
                "end_date": None,
            },
        }
        summary = """
        Project Name: Apollo Revamp
        Project Owner: Sam Lee
        Timeline Start Date: 2026-03-01
        """

        result = extract_structured_data(summary, schema)

        self.assertEqual(result["project_name"], "Apollo Revamp")
        self.assertEqual(result["project_owner"], "Sam Lee")
        self.assertEqual(result["timeline"]["start_date"], "2026-03-01")
        self.assertIsNone(result["timeline"]["end_date"])

    def test_missing_field_returns_null(self) -> None:
        schema = {"scope": None, "owner": None}
        summary = "We discussed multiple options and agreed to continue discovery."

        result = extract_structured_data(summary, schema)

        self.assertEqual(result, {"scope": None, "owner": None})

    def test_unknown_tokens_are_treated_as_null(self) -> None:
        schema = {"owner": None, "budget": None}
        summary = """
        Owner: TBD
        Budget: n/a
        """

        result = extract_structured_data(summary, schema)

        self.assertIsNone(result["owner"])
        self.assertIsNone(result["budget"])

    def test_type_coercion_for_bool_number_and_list(self) -> None:
        schema = {
            "blocked": False,
            "estimated_weeks": 0,
            "stakeholders": [],
        }
        summary = """
        Blocked: yes
        Estimated Weeks: 6
        Stakeholders: Product, Engineering, Design
        """

        result = extract_structured_data(summary, schema)

        self.assertTrue(result["blocked"])
        self.assertEqual(result["estimated_weeks"], 6)
        self.assertEqual(
            result["stakeholders"],
            ["Product", "Engineering", "Design"],
        )

    def test_sentence_style_explicit_mentions(self) -> None:
        schema = {"owner": None, "goal": None}
        summary = (
            "The owner is Mia Carter. "
            "For goal: launch a pilot in Q2. "
            "Other items were discussed."
        )

        result = extract_structured_data(summary, schema)

        self.assertEqual(result["owner"], "Mia Carter")
        self.assertEqual(result["goal"], "launch a pilot in Q2")


if __name__ == "__main__":
    unittest.main()
