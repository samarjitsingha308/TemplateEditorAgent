#!/usr/bin/env python3
"""Strict structured information extractor for kickoff summaries.

This utility fills a provided schema/template using only explicitly mentioned
information in a meeting summary. Missing or unknown values are returned as
null (Python None).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any


RAW_UNKNOWN_VALUE_TOKENS = {
    "",
    "n/a",
    "na",
    "none",
    "null",
    "tbd",
    "unknown",
    "not provided",
    "not available",
    "to be decided",
    "not decided",
}


def normalize_label(text: str) -> str:
    """Normalize labels for case-insensitive comparison."""
    if not text:
        return ""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    text = re.sub(r"[^A-Za-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


UNKNOWN_VALUE_TOKENS = {
    normalize_label(token) for token in RAW_UNKNOWN_VALUE_TOKENS
}
UNKNOWN_VALUE_TOKENS_COMPACT = {
    normalize_label(token).replace(" ", "") for token in RAW_UNKNOWN_VALUE_TOKENS
}


def label_to_regex(label: str) -> str:
    """Convert normalized label text into a tolerant word-separator regex."""
    words = [re.escape(w) for w in label.split() if w]
    if not words:
        return ""
    return r"\b" + r"[\s_\-/]*".join(words) + r"\b"


def candidate_labels(path: list[str]) -> list[str]:
    """Build matching label candidates for a schema field path."""
    if not path:
        return []
    labels: list[str] = []
    full = normalize_label(" ".join(path))
    leaf = normalize_label(path[-1])
    if full:
        labels.append(full)
    if leaf and leaf not in labels:
        labels.append(leaf)
    return labels


def is_unknown_value(raw_value: str) -> bool:
    """Return True when value explicitly signals missing information."""
    normalized = normalize_label(raw_value)
    return (
        normalized in UNKNOWN_VALUE_TOKENS
        or normalized.replace(" ", "") in UNKNOWN_VALUE_TOKENS_COMPACT
    )


def clean_value(raw_value: str) -> str | None:
    """Trim extracted value and convert explicit unknown markers to null."""
    value = raw_value.strip().strip('"').strip("'").strip()
    if is_unknown_value(value):
        return None
    return value if value else None


def build_line_kv_index(summary: str) -> dict[str, list[str]]:
    """Index explicit key-value lines for quick lookup.

    Supported explicit styles:
      - Field: Value
      - Field = Value
      - - Field: Value
      - * Field = Value
    """
    index: dict[str, list[str]] = {}
    pattern = re.compile(
        r"^\s*(?:[-*]\s*)?([A-Za-z0-9][A-Za-z0-9\s_\-/().]{0,120}?)\s*[:=]\s*(.+?)\s*$"
    )
    for line in summary.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        key = normalize_label(match.group(1))
        value = match.group(2).strip()
        if not key or not value:
            continue
        index.setdefault(key, []).append(value)
    return index


def parse_bool(value: str) -> bool | None:
    lowered = normalize_label(value)
    if lowered in {"true", "yes", "y", "1"}:
        return True
    if lowered in {"false", "no", "n", "0"}:
        return False
    return None


def parse_int(value: str) -> int | None:
    if re.fullmatch(r"[+-]?\d+", value.strip()):
        return int(value.strip())
    return None


def parse_float(value: str) -> float | None:
    if re.fullmatch(r"[+-]?(?:\d+\.\d+|\d+)", value.strip()):
        return float(value.strip())
    return None


def parse_list(value: str) -> list[Any] | None:
    candidate = value.strip()
    if candidate.startswith("[") and candidate.endswith("]"):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass

    if "," in candidate:
        parts = [item.strip() for item in candidate.split(",")]
    elif ";" in candidate:
        parts = [item.strip() for item in candidate.split(";")]
    else:
        parts = [candidate]

    cleaned = [item for item in parts if clean_value(item) is not None]
    return cleaned if cleaned else None


def coerce_to_template_type(raw_value: str, template_node: Any) -> Any:
    """Coerce a raw extracted string to the template node type when possible."""
    value = clean_value(raw_value)
    if value is None:
        return None

    if isinstance(template_node, bool):
        return parse_bool(value)

    if isinstance(template_node, int) and not isinstance(template_node, bool):
        return parse_int(value)

    if isinstance(template_node, float):
        return parse_float(value)

    if isinstance(template_node, list):
        return parse_list(value)

    # For null/string/default unknown types, keep explicit textual value.
    return value


def extract_from_sentences(summary: str, label: str) -> str | None:
    """Extract explicit sentence-style mentions for a field label."""
    label_pattern = label_to_regex(label)
    if not label_pattern:
        return None

    patterns = [
        # "The project owner is Sam."
        rf"(?:^|[.\n;])\s*(?:the\s+)?{label_pattern}\s*(?:is|are|was|were|will\s+be|to\s+be)\s+(.+?)(?=[.\n;]|$)",
        # "For project owner: Sam"
        rf"(?:^|[.\n;])\s*(?:for\s+)?{label_pattern}\s*[:\-]\s+(.+?)(?=[.\n;]|$)",
    ]

    for pattern in patterns:
        match = re.search(pattern, summary, flags=re.IGNORECASE | re.DOTALL)
        if match:
            captured = match.group(1).strip()
            if captured:
                return captured
    return None


def extract_raw_value(
    path: list[str], summary: str, line_index: dict[str, list[str]]
) -> str | None:
    """Get the first explicit raw value for a schema path."""
    labels = candidate_labels(path)
    for label in labels:
        if label in line_index:
            for value in line_index[label]:
                cleaned = clean_value(value)
                if cleaned is not None:
                    return value

    for label in labels:
        sentence_value = extract_from_sentences(summary, label)
        if sentence_value is not None:
            cleaned = clean_value(sentence_value)
            if cleaned is not None:
                return sentence_value
    return None


def fill_schema(schema_node: Any, path: list[str], summary: str, line_index: dict[str, list[str]]) -> Any:
    """Fill schema recursively while preserving exact structure."""
    if isinstance(schema_node, dict):
        return {
            key: fill_schema(value, path + [key], summary, line_index)
            for key, value in schema_node.items()
        }

    if isinstance(schema_node, list):
        raw = extract_raw_value(path, summary, line_index)
        if raw is None:
            return None
        return coerce_to_template_type(raw, schema_node)

    raw = extract_raw_value(path, summary, line_index)
    if raw is None:
        return None
    coerced = coerce_to_template_type(raw, schema_node)
    return coerced


def extract_structured_data(summary: str, schema_template: Any) -> Any:
    """Public extraction entrypoint."""
    line_index = build_line_kv_index(summary)
    return fill_schema(schema_template, [], summary, line_index)


def load_summary(args: argparse.Namespace) -> str:
    if args.summary is not None and args.summary_file is not None:
        raise ValueError("Use either --summary or --summary-file, not both.")
    if args.summary_file is not None:
        with open(args.summary_file, "r", encoding="utf-8") as handle:
            return handle.read()
    if args.summary is not None:
        return args.summary
    raise ValueError("Either --summary or --summary-file is required.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract structured JSON from kickoff summary using a template schema."
    )
    parser.add_argument(
        "--schema",
        required=True,
        help="Path to JSON schema/template file.",
    )
    parser.add_argument(
        "--summary-file",
        help="Path to plain-text meeting summary file.",
    )
    parser.add_argument(
        "--summary",
        help="Meeting summary text (alternative to --summary-file).",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:
        args = parse_args(argv)
        with open(args.schema, "r", encoding="utf-8") as handle:
            schema_template = json.load(handle)
        summary = load_summary(args)
        result = extract_structured_data(summary=summary, schema_template=schema_template)
        if args.pretty:
            print(json.dumps(result, indent=2, ensure_ascii=True))
        else:
            print(json.dumps(result, ensure_ascii=True))
        return 0
    except Exception as exc:  # pragma: no cover - CLI error path
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
