# VonBrubeck MCP Discovery Server

[![mcptry](https://mcptry.com/badge/io.github.dodge1218/vonbrubeck-discovery-mcp)](https://mcptry.com/servers/io.github.dodge1218/vonbrubeck-discovery-mcp)

Zero-dependency Python 3 read-only MCP discovery server for [VonBrubeck LLC](https://www.vonbrubeck.com/services/mcp-security).

- **Live Remote MCP (Streamable HTTP):** `https://www.vonbrubeck.com/mcp`
- **Live Read-Only A2A v1.0 (JSON-RPC):** `https://www.vonbrubeck.com/a2a`
- **Agent Card:** `https://www.vonbrubeck.com/.well-known/agent-card.json`

## Run over HTTP
```bash
python server.py --http --host 127.0.0.1 --port 8765
```

Endpoints:
- `GET /health` → `{ "status": "ok" }`
- `POST /mcp` → MCP JSON-RPC 2.0

## Run over stdio
```bash
python server.py --stdio
```

## Supported MCP methods
- `initialize`
- `notifications/initialized`
- `tools/list`
- `tools/call`

## Tools
- `get_service_catalog`
- `get_public_research`
- `generate_scoping_brief_template`

## Deployment notes
- Reads `../artifacts/service-catalog.json` relative to `server.py`.
- CORS is enabled with `Access-Control-Allow-Origin: *`.
- The server is read-only and does not require credentials.
- Human authorization is required before any testing or code transfer.
