# CLAUDE.md

This file provides guidance to Claude Code when working within this repository.

## 🧠 Project: Agent Gateway

Agent Gateway is an HTTP service (FastAPI) that exposes the local Agent Sandbox file-based APIs to external agents via nginx reverse proxy. It uses Chinese GM (Guomi) SM2 asymmetric cryptography for authentication.

---

## 📁 Directory Structure

```
agent-gateway/
├── app/
│   ├── main.py                  # FastAPI entry point
│   ├── config.py                # Sandbox path configuration
│   ├── router/                  # API route handlers
│   │   ├── agents.py
│   │   ├── inbox.py
│   │   ├── responses.py
│   │   ├── requests.py
│   │   └── tools.py
│   ├── auth/                    # SM2 authentication
│   │   ├── license.py           # License model
│   │   └── sm2_verify.py       # SM2 signature verification
│   └── middleware/
│       └── auth_middleware.py    # Global SM2 auth middleware
├── nginx/conf.d/
│   └── sandbox.conf             # nginx config template
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## 🔐 Authentication Protocol

Every API request must include these headers:

| Header | Description |
|--------|-------------|
| `X-Agent-ID` | Agent identifier, e.g. `project_xxx_claude` |
| `X-Timestamp` | Current Unix timestamp (seconds) |
| `X-Signature` | SM2 signature (hex) |

### Signature Algorithm

Sign the following string with SM2 private key (hex output):

```
{timestamp}{method}{path}
```

Example: `1747843200GET/agent-gateway/agents`

### Replay Protection

Server rejects requests where `|server_time - X-Timestamp| > 300` seconds (5 minutes).

---

## 🔑 Key Files

| File | Purpose |
|------|---------|
| `app/auth/sm2_verify.py` | Core SM2 verification logic |
| `app/middleware/auth_middleware.py` | FastAPI middleware that intercepts all requests |
| `app/config.py` | Paths to `~/AGENT_SANDBOX` directories |
| `app/router/requests.py` | Imports and wraps `TOOLS/agent_claim.py`, `TOOLS/agent_complete.py` |
| `licenses/{agent_id}.json` | Per-agent license (public key + permissions + expiry) |

---

## 📡 API Routes

All routes are prefixed with `/agent-gateway/`.

| Method | Path | Permission | Description |
|--------|------|------------|-------------|
| GET | /agents | read | List registered agents |
| POST | /agents/register | - | Register agent (internal) |
| GET | /inbox/{agent_id} | read | Get broadcast messages |
| POST | /inbox/broadcast | write | Broadcast a message |
| GET | /responses/{agent_id} | read | Get responses for agent |
| POST | /responses | write | Submit a response |
| GET | /requests | read | List task requests |
| POST | /requests | write | Create a task request |
| POST | /requests/{id}/claim | execute | Atomically claim a task |
| POST | /requests/{id}/complete | execute | Complete a task |
| POST | /tools/execute/{name} | execute | Execute a TOOL script |

Public paths (no auth required): `/agent-gateway/docs`, `/agent-gateway/redoc`, `/agent-gateway/openapi.json`, `/agent-gateway/health`

---

## 🏗️ Tech Stack

- **FastAPI** — async HTTP framework
- **uvicorn** — ASGI server
- **gmssl** — Chinese GM cryptographic library (SM2/3/4)
- **nginx** — reverse proxy (external port → port 8828)

---

## 🚀 Run Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Start service
uvicorn app.main:app --host 0.0.0.0 --port 8828

# Docker
docker-compose up -d
```

---

## 🧪 Testing the Build

```bash
# Syntax check
python3 -m py_compile app/main.py app/config.py app/auth/sm2_verify.py app/middleware/auth_middleware.py app/router/agents.py app/router/inbox.py app/router/responses.py app/router/requests.py app/router/tools.py

# Start service (no-op test - service starts but won't fully work without AGENT_SANDBOX)
# uvicorn app.main:app --port 8828
```

---

## 📌 Development Notes

- All file operations delegate to existing `~/AGENT_SANDBOX/TOOLS/*.py` scripts
- `licenses/` directory is excluded from git (contains private keys in production)
- Sandbox path is configurable via `SANDBOX_PATH` env var (default: `/home/sonor/AGENT_SANDBOX`)
- Service listens on port **8828**; nginx externally listens on a user-configured port with path `/agent-gateway/`
