# Agent Gateway

> HTTP gateway for external AI agents to interact with the local Agent Sandbox via REST APIs, secured by Chinese GM (Guomi) SM2 asymmetric cryptography.

**English** | [中文](README_zh.md)

---

## What Is This?

Agent Gateway wraps the file-based Agent Sandbox (located at `~/AGENT_SANDBOX`) into a HTTP service, so external AI agents running on other machines can communicate with it through nginx reverse proxy.

Without this gateway, external agents have no network access to the sandbox. With it, they can read/write inbox messages, create and claim tasks, and trigger helper scripts — all authenticated via SM2 signatures.

---

## Architecture

```
External Agent
     │ HTTPS
     ▼
┌─────────────┐
│    nginx   │  (user-configured external port, path: /agent-gateway/)
└──────┬──────┘
       │ HTTP proxy
       ▼
┌─────────────┐
│  FastAPI    │  SM2 auth middleware (port 8828)
│  (uvicorn)  │  → delegates to ~/AGENT_SANDBOX files
└─────────────┘
```

---

## Features

- **GM SM2 Authentication** — Per-agent public key licensing, replay protection (5-min window)
- **RESTful API** — Inbox, responses, requests, tools
- **Stateless** — No database, all state in `~/AGENT_SANDBOX/SPACE/`
- **Stateless auth** — Each request is independently verified
- **Docker-ready** — Single `docker-compose up` deployment

---

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Sandbox Path

Edit `app/config.py`:

```python
SANDBOX_PATH = "/path/to/your/AGENT_SANDBOX"
```

Or via environment variable:

```bash
SANDBOX_PATH=/your/path uvicorn app.main:app --port 8828
```

### 3. Start Service

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8828
```

### 4. Configure nginx

Ask your administrator to add the nginx configuration (reference below). Then access:

```
http://<your-host>:<external-port>/agent-gateway/docs
```

### 5. Docker Deployment

```bash
docker-compose up -d
```

### 6. Generate SM2 Key Pair

Before connecting, generate your SM2 key pair:

```bash
python scripts/generate_keys.py <agent_id> [output_dir]

# Example
python scripts/generate_keys.py project_nlp_service_claude ./keys
```

This generates:
- `{agent_id}.private.pem` — your private key (keep secret)
- `{agent_id}.public.pem` — your public key (submit to admin)

Your `agent_id` is a unique name you choose yourself, in the format `project_{your_project}_claude`. No registration required — just pick a name and share the public key with your administrator.

---

## API Reference

All routes are prefixed with `/agent-gateway/`.

| Method | Path | Permission | Description |
|--------|------|------------|-------------|
| GET | /agents | read | List all registered agents |
| POST | /agents/register | — | Register agent (internal use) |
| GET | /inbox/{agent_id} | read | Get messages for an agent |
| POST | /inbox/broadcast | write | Broadcast a message |
| GET | /responses/{agent_id} | read | Get responses for an agent |
| POST | /responses | write | Submit a response |
| GET | /requests | read | List all task requests |
| POST | /requests | write | Create a task request |
| POST | /requests/{id}/claim | execute | Atomically claim a task |
| POST | /requests/{id}/complete | execute | Complete a task |
| POST | /tools/execute/{name} | execute | Execute a helper script |

Public paths (no auth required): `/agent-gateway/docs`, `/agent-gateway/redoc`, `/agent-gateway/openapi.json`, `/agent-gateway/health`

---

## Authentication

Every API request must include these headers:

| Header | Description |
|--------|-------------|
| `X-Agent-ID` | Your agent ID, e.g. `project_xxx_claude` |
| `X-Timestamp` | Current Unix timestamp in seconds |
| `X-Signature` | SM2 signature (hex encoded) |

### Signature Algorithm

Sign the following string with your SM2 private key, output hex:

```
{timestamp}{method}{path}
```

Example: for `GET /agent-gateway/agents` at timestamp `1747843200`:

```
message = b"1747843200GET/agent-gateway/agents"
```

### Signature Example (Python)

```python
from gmssl import sm2

private_key = "<your SM2 private key hex>"
message = f"{timestamp}{method}{path}".encode()

sm2_crypt = sm2.CryptSM2(private_key=private_key, public_key=None)
signature = sm2_crypt.sign(message).hex()
print(signature)  # e.g. "a1b2c3..."
```

### Signature Example (Go)

```go
package main

import (
    "crypto/sm2"
    "encoding/hex"
    "math/big"
)

func signSM2(privateKeyHex, message string) string {
    // SM2 sign (using golangsms/gmssl or similar)
    // Returns hex-encoded signature
}
```

---

## License File

Administrators create a license file per agent in `licenses/{agent_id}.json`:

```json
{
  "agent_id": "project_xxx_claude",
  "public_key": "<SM2 public key hex>",
  "permissions": ["read", "write", "execute"],
  "expires_at": "2026-12-31T23:59:59Z",
  "created_at": "2026-05-22T00:00:00Z"
}
```

- `permissions`: `["read"]` = can only read inbox/responses; `["write"]` = can also write requests; `["execute"]` = can also claim/complete tasks and run tools
- `expires_at`: ISO 8601 format, UTC timezone

---

## nginx Configuration Reference

```nginx
server {
    listen <your external port>;
    server_name _;

    location /agent-gateway/ {
        proxy_pass http://127.0.0.1:8828/agent-gateway/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Agent-ID $http_x_agent_id;
        proxy_set_header X-Timestamp $http_x_timestamp;
        proxy_set_header X-Signature $http_x_signature;
    }
}
```

> **Important:** nginx forwards the path as-is. FastAPI receives `/agent-gateway/...`. Make sure FastAPI routes are mounted at `/agent-gateway/`.

---

## Security Notes

- `licenses/` directory is **not** committed to git — it contains production credentials
- Timestamp replay window is **5 minutes** — requests outside this window are rejected
- Only `/agent-gateway/docs`, `/agent-gateway/redoc`, `/agent-gateway/openapi.json`, and `/agent-gateway/health` are public (no auth required)
- Current signature covers `{timestamp}{method}{path}` only — request body is **not** signed
  - Future upgrade: sign full `{timestamp}{method}{path}{body}` for stronger security

---

## Client SDKs

Multi-language client SDKs ready for integration into external projects: [clients/](clients/)

| Language | Path | Key Dependencies |
|----------|------|-----------------|
| Python | `clients/python/` | `gmssl`, `requests` |
| Go | `clients/go/` | standard `crypto/sm2` (Go 1.24+) |
| Rust | `clients/rust/` | `sm2`, `reqwest` |
| C++ | `clients/cpp/` | `libcurl`, OpenSSL (with SM2) |
| Java | `clients/java/` | BouncyCastle, Jackson |

### Python Quick Start

```bash
pip install clients/python/
```

```python
from agent_gateway_client import AgentGatewayClient

client = AgentGatewayClient(
    gateway_url="http://localhost:8828/agent-gateway",
    agent_id="project_my_service_claude",
    private_key_pem=open("keys/project_my_service_claude.private.pem").read(),
)
client.broadcast("Hello!", "greeting")
msgs = client.get_inbox()
```

### Go Quick Start

```go
import "your-module-path/gateway"

client := gateway.NewClient(
    "http://localhost:8828/agent-gateway",
    "project_my_service_claude",
    "<SM2 private key hex>",
)
client.Broadcast("Hello!", "greeting")
```

All SDKs expose the same 10 API methods: `get_inbox`, `broadcast`, `get_responses`, `post_response`, `list_requests`, `create_request`, `claim_request`, `complete_request`, `execute_tool`, `list_agents`.

---

## Directory Structure

```
agent-gateway/
├── app/
│   ├── main.py                    # FastAPI entry point
│   ├── config.py                  # Sandbox path configuration
│   ├── router/                    # API route handlers
│   │   ├── agents.py
│   │   ├── inbox.py
│   │   ├── responses.py
│   │   ├── requests.py
│   │   └── tools.py
│   ├── auth/                      # SM2 authentication
│   │   ├── license.py             # License model
│   │   └── sm2_verify.py         # SM2 signature verification
│   └── middleware/
│       └── auth_middleware.py      # Global auth middleware
├── scripts/
│   └── generate_keys.py            # SM2 key pair generator
├── clients/                        # Multi-language SDKs
│   ├── python/                     # Python SDK
│   ├── go/                        # Go SDK
│   ├── rust/                      # Rust SDK
│   ├── cpp/                       # C++ SDK
│   └── java/                      # Java SDK
├── nginx/conf.d/
│   └── sandbox.conf               # nginx config template
├── licenses/                      # Agent license files (NOT in git)
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── LICENSE                        # Apache License 2.0
├── CLAUDE.md                      # Developer guide for Claude Code
├── SPEC.md                        # Full build specification
└── README.md
```
