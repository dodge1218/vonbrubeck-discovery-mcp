#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from socket import socket

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "server.py"


def free_port() -> int:
    with socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def request(url: str, payload: dict | None = None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status, resp.headers, resp.read().decode()


def start_server(port: int):
    proc = subprocess.Popen([sys.executable, str(SERVER), "--http", "--host", "127.0.0.1", "--port", str(port)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    url = f"http://127.0.0.1:{port}/health"
    for _ in range(50):
        try:
            status, _, body = request(url)
            if status == 200 and json.loads(body)["status"] == "ok":
                return proc
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("server did not start")


def call(port: int, payload: dict):
    return request(f"http://127.0.0.1:{port}/mcp", payload)


def main() -> int:
    port = free_port()
    proc = start_server(port)
    try:
        status, headers, body = request(f"http://127.0.0.1:{port}/health")
        assert status == 200
        assert json.loads(body) == {"status": "ok"}
        assert headers.get("Access-Control-Allow-Origin") == "*"

        status, _, body = call(port, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        init = json.loads(body)
        assert status == 200 and init["result"]["protocolVersion"] == "2025-03-26"

        status, _, body = call(port, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools = json.loads(body)["result"]["tools"]
        assert len(tools) == 3
        assert {t["name"] for t in tools} == {"get_service_catalog", "get_public_research", "generate_scoping_brief_template"}

        for i, name in enumerate(["get_service_catalog", "get_public_research", "generate_scoping_brief_template"], start=3):
            payload = {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": {"system_type": "MCP server", "decision_needed": "Security review", "target_timing": "ASAP"}}}
            _, _, body = call(port, payload)
            result = json.loads(body)["result"]
            text = json.loads(result["content"][0]["text"])
            assert isinstance(text, dict)
            if name == "get_service_catalog":
                assert text["service_catalog"]["provider"]["contact_email"] == "ryan@vonbrubeck.com"
            elif name == "get_public_research":
                assert "disclaimer" in text and "verified_public_research" in text
            else:
                assert text["template"]["to"] == "ryan@vonbrubeck.com"
                assert "Never include source code" in text["template"]["warnings"][0]

        _, _, body = call(port, {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "nope", "arguments": {}}})
        err = json.loads(body)["error"]
        assert err["code"] == -32602
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
