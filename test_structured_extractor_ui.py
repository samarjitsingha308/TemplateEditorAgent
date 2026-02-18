import unittest

from structured_extractor_ui import extract_from_payload, parse_schema_text


class StructuredExtractorUITests(unittest.TestCase):
    def test_parse_schema_text_rejects_empty(self) -> None:
        with self.assertRaises(ValueError):
            parse_schema_text("")

    def test_parse_schema_text_rejects_invalid_json(self) -> None:
        with self.assertRaises(ValueError):
            parse_schema_text("{invalid}")

    def test_extract_from_payload_returns_structured_output(self) -> None:
        payload = {
            "schema_text": '{"project_name": null, "project_owner": null}',
            "summary_text": "Project Name: Apollo",
        }

        result = extract_from_payload(payload)

        self.assertEqual(
            result,
            {"project_name": "Apollo", "project_owner": None},
        )

    def test_extract_from_payload_requires_string_summary(self) -> None:
        payload = {
            "schema_text": '{"owner": null}',
            "summary_text": 123,
        }
        with self.assertRaises(ValueError):
            extract_from_payload(payload)


if __name__ == "__main__":
    unittest.main()
