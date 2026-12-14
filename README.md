# VonBrubeck MCP Discovery Server

Zero-dependency Python 3 read-only MCP discovery server.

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
