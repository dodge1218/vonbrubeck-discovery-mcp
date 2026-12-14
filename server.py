#!/usr/bin/env python3
"""VonBrubeck read-only MCP discovery server.

Stdlib-only JSON-RPC 2.0 over stdio or Streamable HTTP.
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple

SERVER_NAME = "vonbrubeck-security-discovery"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSION = "2025-03-26"
_LOCAL_CATALOG = Path(__file__).resolve().parent / "artifacts" / "service-catalog.json"
CATALOG_PATH = _LOCAL_CATALOG if _LOCAL_CATALOG.exists() else Path(__file__).resolve().parent.parent / "artifacts" / "service-catalog.json"


def load_catalog() -> Dict[str, Any]:
    with CATALOG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def public_research(catalog: Dict[str, Any]) -> Dict[str, Any]:
    return catalog["verified_public_research"]


def scoping_brief_template(params: Dict[str, Any], catalog: Dict[str, Any]) -> Dict[str, Any]:
    provider = catalog["provider"]
    return {
        "to": provider["contact_email"],
        "subject": "Security scoping brief request",
        "body": (
            "Hello Ryan,\n\n"
            "We would like to discuss a potential security engagement.\n\n"
            f"System/component type: {params.get('system_type', 'Please describe the system or component')}\n"
            f"Decision needed: {params.get('decision_needed', 'Please describe the decision your team needs to make')}\n"
            f"Target timing: {params.get('target_timing', 'Please provide your target timing or release date')}\n\n"
            "Please note: do not include source code, API keys, tokens, credentials, or other sensitive secrets in the first message. "
            "Human authorization is required before any code transfer or testing.\n\n"
            "Best,\n"
            "[Your name / organization]"
        ),
        "warnings": [
            "Never include source code or credentials in the first message.",
            "Human authorization is required before any testing or code transfer.",
        ],
    }


def tools_spec() -> List[Dict[str, Any]]:
    return [
        {"name": "get_service_catalog", "description": "Return the verified service catalog.", "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "get_public_research", "description": "Return verified public research with disclaimer.", "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "generate_scoping_brief_template", "description": "Generate a credential-free scoping email template.", "inputSchema": {"type": "object", "properties": {"system_type": {"type": "string"}, "decision_needed": {"type": "string"}, "target_timing": {"type": "string"}}, "additionalProperties": False}},
    ]


def make_response(id_: Any, result: Any = None, error: Any = None) -> Dict[str, Any]:
    resp = {"jsonrpc": "2.0", "id": id_}
    if error is not None:
        resp["error"] = error
    else:
        resp["result"] = result
    return resp


def json_text(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def handle_request(payload: Dict[str, Any], catalog: Dict[str, Any]) -> Tuple[int, Dict[str, Any] | None]:
    method = payload.get("method")
    rpc_id = payload.get("id")
    if payload.get("jsonrpc") != "2.0":
        return 400, make_response(rpc_id, error={"code": -32600, "message": "Invalid Request"})
    if method == "notifications/initialized":
        return 202, None
    if method == "initialize":
        return 200, make_response(rpc_id, result={"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}}, "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}})
    if method == "tools/list":
        return 200, make_response(rpc_id, result={"tools": tools_spec()})
    if method == "tools/call":
        params = payload.get("params") or {}
        name = params.get("name")
        tool_args = params.get("arguments") or {}
        if name == "get_service_catalog":
            content = {"service_catalog": catalog}
        elif name == "get_public_research":
            content = {"disclaimer": catalog["verified_public_research"]["disclaimer"], "verified_public_research": public_research(catalog)}
        elif name == "generate_scoping_brief_template":
            content = {"template": scoping_brief_template(tool_args, catalog)}
        else:
            return 200, make_response(rpc_id, error={"code": -32602, "message": f"Unknown tool: {name}"})
        return 200, make_response(rpc_id, result={"content": [{"type": "text", "text": json_text(content)}], "isError": False})
    return 200, make_response(rpc_id, error={"code": -32601, "message": f"Method not found: {method}"})


class Handler(BaseHTTPRequestHandler):
    catalog = load_catalog()

    def _send(self, code: int, body: str = "", content_type: str = "application/json"):
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        if body:
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body.encode("utf-8"))))
        self.end_headers()
        if body:
            self.wfile.write(body.encode("utf-8"))

    def do_OPTIONS(self):
        self._send(204)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, json_text({"status": "ok"}))
        else:
            self._send(404, json_text({"error": "not found"}))

    def do_POST(self):
        if self.path != "/mcp":
            self._send(404, json_text({"error": "not found"}))
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            self._send(400, json_text(make_response(None, error={"code": -32700, "message": "Parse error"})))
            return
        code, resp = handle_request(payload, self.catalog)
        if resp is None:
            self._send(code)
        else:
            self._send(code, json_text(resp))

    def log_message(self, fmt, *args):
        return


def run_http(host: str, port: int):
    ThreadingHTTPServer((host, port), Handler).serve_forever()


def run_stdio():
    catalog = Handler.catalog
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json_text(make_response(None, error={"code": -32700, "message": "Parse error"})) + "\n")
            sys.stdout.flush()
            continue
        code, resp = handle_request(payload, catalog)
        if resp is not None:
            sys.stdout.write(json_text(resp) + "\n")
            sys.stdout.flush()


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--http", action="store_true")
    mode.add_argument("--stdio", action="store_true")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    if args.http:
        run_http(args.host, args.port)
    else:
        run_stdio()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
