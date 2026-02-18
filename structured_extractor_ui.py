#!/usr/bin/env python3
"""Web UI for strict structured kickoff summary extraction."""

from __future__ import annotations

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from structured_extractor import extract_structured_data


MAX_BODY_BYTES = 2 * 1024 * 1024
INDEX_HTML_PATH = Path(__file__).resolve().parent / "ui" / "index.html"


def parse_schema_text(schema_text: str) -> Any:
    """Parse schema text into a Python object."""
    if not isinstance(schema_text, str) or not schema_text.strip():
        raise ValueError("schema_text must be a non-empty JSON string.")
    try:
        return json.loads(schema_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"schema_text is not valid JSON: {exc.msg}") from exc


def extract_from_payload(payload: dict[str, Any]) -> Any:
    """Extract structured data from request payload."""
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")

    schema_text = payload.get("schema_text")
    summary_text = payload.get("summary_text", "")

    if not isinstance(summary_text, str):
        raise ValueError("summary_text must be a string.")

    schema_template = parse_schema_text(schema_text)
    return extract_structured_data(summary=summary_text, schema_template=schema_template)


class StructuredExtractorUIHandler(BaseHTTPRequestHandler):
    """HTTP handler serving UI and extraction endpoint."""

    server_version = "StructuredExtractorUI/1.0"

    def _send_json(self, status_code: int, payload: Any) -> None:
        encoded = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _send_html(self, status_code: int, html_text: str) -> None:
        encoded = html_text.encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _read_json_body(self) -> dict[str, Any]:
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            raise ValueError("Content-Length header is required.")
        try:
            content_length = int(length_header)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if content_length < 0:
            raise ValueError("Invalid Content-Length header.")
        if content_length > MAX_BODY_BYTES:
            raise ValueError("Request body too large.")

        raw = self.rfile.read(content_length)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Request body is not valid JSON: {exc.msg}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("Request body must be a JSON object.")
        return parsed

    def do_GET(self) -> None:  # noqa: N802
        if self.path in {"/", "/index.html"}:
            try:
                html_text = INDEX_HTML_PATH.read_text(encoding="utf-8")
            except FileNotFoundError:
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": "UI index file not found."},
                )
                return
            self._send_html(HTTPStatus.OK, html_text)
            return

        if self.path == "/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/extract":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            return

        try:
            payload = self._read_json_body()
            result = extract_from_payload(payload)
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except Exception:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Unexpected server error."},
            )
            return

        self._send_json(HTTPStatus.OK, result)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a browser UI for structured kickoff summary extraction."
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to bind (default: 8000).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.port < 1 or args.port > 65535:
        raise ValueError("Port must be between 1 and 65535.")

    server = ThreadingHTTPServer((args.host, args.port), StructuredExtractorUIHandler)
    print(f"Serving Structured Extractor UI at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
