# SPEC.md — Agent Gateway Build Specification

**Date:** 2026-05-22
**Version:** 1.0.0
**Status:** ✅ Built

---

## 1. Project Overview

- **Name:** agent-gateway
- **Location:** `~/codes/agent-gateway/`
- **Purpose:** HTTP gateway (FastAPI) that exposes Agent Sandbox file APIs to external agents, proxied via nginx, authenticated with Chinese GM (Guomi) SM2 asymmetric cryptography.
- **Service Port:** 8828
- **External Path:** `/agent-gateway/`

---

## 2. Directory Structure

```
agent-gateway/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── license.py
│   │   └── sm2_verify.py
│   ├── middleware/
│   │   ├── __init__.py
│   │   └── auth_middleware.py
│   └── router/
│       ├── __init__.py
│       ├── agents.py
│       ├── inbox.py
│       ├── responses.py
│       ├── requests.py
│       └── tools.py
├── scripts/
│   └── generate_keys.py            # SM2 key pair generator
├── clients/                        # Multi-language SDKs
│   ├── python/
│   ├── go/
│   ├── rust/
│   ├── cpp/
│   └── java/
├── nginx/conf.d/
│   └── sandbox.conf
├── licenses/
│   └── .gitkeep
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── LICENSE                     # Apache License 2.0
├── .gitignore
├── CLAUDE.md
├── README.md
└── README_zh.md
```

---

## 3. Dependencies

**File:** `requirements.txt`
```
fastapi==0.115.0
uvicorn[standard]==0.30.6
gmssl==3.2.3
pydantic==2.9.2
python-multipart==0.0.12
```

---

## 4. Configuration

**File:** `app/config.py`
```python
import os

SANDBOX_PATH = os.environ.get("SANDBOX_PATH", "/home/sonor/AGENT_SANDBOX")
LICENSES_PATH = os.environ.get("LICENSES_PATH", "./licenses")

TOOLS_PATH = os.path.join(SANDBOX_PATH, "TOOLS")
SPACE_PATH = os.path.join(SANDBOX_PATH, "SPACE")
AGENTS_PATH = os.path.join(SPACE_PATH, "agents")
INBOX_PATH = os.path.join(SPACE_PATH, "inbox")
REQUESTS_PATH = os.path.join(SPACE_PATH, "requests")
RESPONSES_PATH = os.path.join(SPACE_PATH, "responses")
```

---

## 5. Auth Module

### 5.1 License Model

**File:** `app/auth/license.py`
```python
from pydantic import BaseModel
from datetime import datetime


class License(BaseModel):
    agent_id: str
    public_key: str
    permissions: list[str]
    expires_at: datetime
    created_at: datetime

    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions
```

### 5.2 SM2 Verifier

**File:** `app/auth/sm2_verify.py`

- Loads `licenses/{agent_id}.json` on demand, caches in memory
- Verifies SM2 signature of `{timestamp}{method}{path}`
- **Note:** Request body is **not** currently signed — see Section 13 for planned security upgrade
- Enforces 5-minute replay window
- Returns `(success: bool, error_message: str | None)`

### 5.3 Auth Middleware

**File:** `app/middleware/auth_middleware.py`

- Starlette `BaseHTTPMiddleware` subclass
- Intercepts all requests except: `/agent-gateway/docs`, `/agent-gateway/redoc`, `/agent-gateway/openapi.json`, `/agent-gateway/health`
- Reads headers `X-Agent-ID`, `X-Timestamp`, `X-Signature`
- Injects `request.state.agent_id` for downstream route handlers

---

## 6. Main Application

**File:** `app/main.py`

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import LICENSES_PATH
from app.auth.sm2_verify import SM2Verifier
from app.middleware.auth_middleware import AuthMiddleware
from app.router import agents, inbox, responses, requests, tools


def create_app() -> FastAPI:
    app = FastAPI(title="Agent Gateway", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    verifier = SM2Verifier(LICENSES_PATH)
    app.add_middleware(AuthMiddleware, verifier=verifier)

    app.include_router(agents.router, prefix="/agent-gateway", tags=["agents"])
    app.include_router(inbox.router, prefix="/agent-gateway", tags=["inbox"])
    app.include_router(responses.router, prefix="/agent-gateway", tags=["responses"])
    app.include_router(requests.router, prefix="/agent-gateway", tags=["requests"])
    app.include_router(tools.router, prefix="/agent-gateway", tags=["tools"])

    @app.get("/agent-gateway/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()
```

---

## 7. API Routes

### 7.1 agents.py
| Method | Path | Description |
|--------|------|-------------|
| GET | /agent-gateway/agents | List all registered agents from `SPACE/agents/*.json` |
| POST | /agent-gateway/agents/register | Write new agent to `SPACE/agents/{agent_id}.json` |

### 7.2 inbox.py
| Method | Path | Description |
|--------|------|-------------|
| GET | /agent-gateway/inbox/{agent_id} | Read messages from `SPACE/inbox/` where `to == agent_id` |
| POST | /agent-gateway/inbox/broadcast | Write message to `SPACE/inbox/{uuid}.json` |

### 7.3 responses.py
| Method | Path | Description |
|--------|------|-------------|
| GET | /agent-gateway/responses/{agent_id} | Read responses from `SPACE/responses/` where `to == agent_id` |
| POST | /agent-gateway/responses | Write response to `SPACE/responses/{uuid}.json` |

### 7.4 requests.py
| Method | Path | Description |
|--------|------|-------------|
| GET | /agent-gateway/requests | List all from `SPACE/requests/*.json` |
| POST | /agent-gateway/requests | Create new request in `SPACE/requests/` |
| POST | /agent-gateway/requests/{id}/claim | Call `TOOLS/agent_claim.py` (atomic lock) |
| POST | /agent-gateway/requests/{id}/complete | Call `TOOLS/agent_complete.py` |

### 7.5 tools.py
| Method | Path | Description |
|--------|------|-------------|
| POST | /agent-gateway/tools/execute/{name} | Dynamically import and run `TOOLS/{name}.py` via `module.main(**params)` |

---

## 8. nginx Configuration Template

**File:** `nginx/conf.d/sandbox.conf`

```nginx
server {
    listen <用户配置的外部端口>;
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

---

## 9. Docker

**File:** `docker-compose.yml`
```yaml
services:
  agent-gateway:
    build: .
    ports:
      - "8828:8828"
    volumes:
      - ~/AGENT_SANDBOX:/home/sonor/AGENT_SANDBOX:ro
      - ./licenses:/app/licenses
    environment:
      - SANDBOX_PATH=/home/sonor/AGENT_SANDBOX
      - LICENSES_PATH=/app/licenses
```

**File:** `Dockerfile`
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
EXPOSE 8828
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8828"]
```

---

## 10. .gitignore

```
licenses/
__pycache__/
*.pyc
.env
*.egg-info/
dist/
build/
.pytest_cache/
.coverage
```

---

## 11. Full Reproduction Steps

```bash
# 1. Create directory structure
mkdir -p ~/codes/agent-gateway/{app/{router,auth,middleware},nginx/conf.d,licenses}

# 2. Create all files (as specified in sections above)

# 3. Syntax validation
cd ~/codes/agent-gateway
python3 -m py_compile app/main.py app/config.py app/auth/license.py \
  app/auth/sm2_verify.py app/middleware/auth_middleware.py \
  app/router/agents.py app/router/inbox.py app/router/responses.py \
  app/router/requests.py app/router/tools.py

# 4. Install dependencies
pip install -r requirements.txt

# 5. Start service
uvicorn app.main:app --host 0.0.0.0 --port 8828

# 6. Verify service responds
curl http://localhost:8828/agent-gateway/health
# Expected: {"status":"ok"}

# 7. Access API docs
# http://localhost:8828/agent-gateway/docs
```


## 12. Key Generation Script

**File:** `scripts/generate_keys.py`

```python
#!/usr/bin/env python3
"""SM2 Key Pair Generator for Agent Gateway"""
import os
import sys
from pathlib import Path
from gmssl import sm2

def generate_keypair(agent_id: str, output_dir: str = ".") -> dict:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    private_key = os.urandom(32).hex()
    sm2_crypt = sm2.CryptSM2(private_key=private_key, public_key=None)
    public_key = sm2_crypt.public_key_to_bytes().hex()
    private_file = output_path / f"{agent_id}.private.pem"
    private_file.write_text(private_key)
    os.chmod(private_file, 0o600)
    public_file = output_path / f"{agent_id}.public.pem"
    public_file.write_text(public_key)
    return {"agent_id": agent_id, "public_key": public_key,
            "private_file": str(private_file), "public_file": str(public_file)}

def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_keys.py <agent_id> [output_dir]")
        sys.exit(1)
    agent_id = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "."
    result = generate_keypair(agent_id, output_dir)
    print(f"Agent ID: {result['agent_id']}")
    print(f"Public Key: {result['public_key']}")
    print(f"Private key saved to: {result['private_file']}")

if __name__ == "__main__":
    main()
```

**Usage:**
```bash
python scripts/generate_keys.py <agent_id> [output_dir]
# Example: python scripts/generate_keys.py project_xxx_claude ./keys
```

**agent_id format:** `project_{your_project_name}_claude` — self-defined, no registration required.

**Output:**
- `{agent_id}.private.pem` — private key (chmod 600)
- `{agent_id}.public.pem` — public key (submit to admin for license creation)

---

## 13. License File Format

**Path:** `licenses/{agent_id}.json`

```json
{
  "agent_id": "project_xxx_claude",
  "public_key": "<SM2 public key hex>",
  "permissions": ["read", "write", "execute"],
  "expires_at": "2026-12-31T23:59:59Z",
  "created_at": "2026-05-22T00:00:00Z"
}
```

---

## 14. Future Security Upgrade (Planned)

**Upgrade: Full-Body SM2 Signing**

Currently the SM2 signature covers only `{timestamp}{method}{path}`, which means the request body could be modified in transit without invalidating the signature.

**Planned change:** Sign the complete message:
```
{timestamp}{method}{path}{body}
```

This requires:
- Client: serialize request body to string (e.g. JSON) and append to signature message
- Server: in `sm2_verify.py`, also pass request body to the verifier and include it in the signed message
- Both client SDKs and server must be updated simultaneously (backward incompatible)

---

## 15. Client SDKs

**Location:** `clients/`

Multi-language client SDKs for external agents to integrate:

```
clients/
├── README.md                      # Overview of all SDKs
├── python/                        # Python SDK (gmssl + requests)
│   ├── agent_gateway_client/__init__.py
│   ├── pyproject.toml
│   └── README.md
├── go/                            # Go SDK (crypto/sm2)
│   ├── client.go                  # Main client
│   ├── gm_sm2.go                 # GM SM2 signature
│   └── README.md
├── rust/                          # Rust SDK (sm2 + reqwest)
│   ├── Cargo.toml
│   ├── src/lib.rs
│   └── README.md
├── cpp/                           # C++ SDK (libcurl + OpenSSL)
│   ├── include/agent_gateway/gateway_client.hpp
│   ├── src/gateway_client.cpp
│   └── README.md
└── java/                          # Java SDK (BouncyCastle)
    ├── pom.xml
    ├── src/main/java/com/agentgateway/sdk/GatewayClient.java
    └── README.md
```

### 15.1 Common API

All SDKs implement the same 10 methods:

| Method | Description |
|--------|-------------|
| `get_inbox(agent_id?)` | Get broadcast messages |
| `broadcast(body, type)` | Broadcast a message |
| `get_responses(agent_id?)` | Get responses for agent |
| `post_response(request_id, body)` | Submit a response |
| `list_requests()` | List all task requests |
| `create_request(type, body)` | Create a new task |
| `claim_request(id)` | Atomically claim a task |
| `complete_request(id, result)` | Complete a task |
| `execute_tool(name, params)` | Execute a tool script |
| `list_agents()` | List registered agents |

### 15.2 SM2 Signature

All SDKs sign `{timestamp}{method}{path}` with SM2 private key.

| Language | SM2 Library |
|----------|-------------|
| Python | `gmssl.sm2.CryptSM2` |
| Go | `crypto/sm2` (stdlib, Go 1.24+) |
| Rust | `sm2` crate |
| C++ | OpenSSL `EC_KEY` with `NID_sm2` (requires GM-compiled OpenSSL) |
| Java | BouncyCastle `SM2Engine` |
