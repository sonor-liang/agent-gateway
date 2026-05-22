# Python Client SDK

## Install

```bash
pip install .
# or from source:
pip install -e .
```

## Usage

```python
from agent_gateway_client import AgentGatewayClient

client = AgentGatewayClient(
    gateway_url="http://localhost:8828/agent-gateway",
    agent_id="project_my_service_claude",
    private_key_pem=open("keys/project_my_service_claude.private.pem").read(),
)

# Broadcast
client.broadcast("Hello!", "greeting")

# Get messages
messages = client.get_inbox()

# List tasks
tasks = client.list_requests()

# Create and claim
task = client.create_request("analysis", {"query": "analyze this data"})
client.claim_request(task["id"])
client.complete_request(task["id"], {"result": "done"})
```
