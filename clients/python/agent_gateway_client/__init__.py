"""
Agent Gateway Python Client SDK

Usage:
    from agent_gateway_client import AgentGatewayClient

    client = AgentGatewayClient(
        gateway_url="http://localhost:8828/agent-gateway",
        agent_id="project_my_service_claude",
        private_key_pem=open("keys/project_my_service_claude.private.pem").read(),
    )

    # Broadcast
    client.broadcast("hello world", "greeting")

    # Get inbox
    messages = client.get_inbox()
"""

import time
import json
import hashlib
from typing import Any, Optional

import requests
from gmssl import sm2


class AgentGatewayClient:
    def __init__(
        self,
        gateway_url: str,
        agent_id: str,
        private_key_pem: str,
        timeout: int = 30,
    ):
        self.gateway_url = gateway_url.rstrip("/")
        self.agent_id = agent_id
        self.private_key = private_key_pem.strip()
        self.timeout = timeout
        self._sm2 = sm2.CryptSM2(private_key=self.private_key, public_key=None)

    def _sign(self, timestamp: str, method: str, path: str) -> str:
        message = f"{timestamp}{method}{path}".encode()
        return self._sm2.sign(message).hex()

    def _headers(self, method: str, path: str) -> dict:
        timestamp = str(int(time.time()))
        signature = self._sign(timestamp, method, path)
        return {
            "X-Agent-ID": self.agent_id,
            "X-Timestamp": timestamp,
            "X-Signature": signature,
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, json_body: Optional[dict] = None) -> dict:
        headers = self._headers(method, path)
        url = f"{self.gateway_url}{path}"
        resp = requests.request(method, url, json=json_body, headers=headers, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    # ---- Inbox ----

    def get_inbox(self, agent_id: Optional[str] = None) -> list[dict]:
        """Get broadcast messages for an agent."""
        aid = agent_id or self.agent_id
        return self._request("GET", f"/inbox/{aid}")

    def broadcast(self, body: str, msg_type: str = "broadcast") -> dict:
        """Broadcast a message to all agents."""
        return self._request("POST", "/inbox/broadcast", {
            "from_agent_id": self.agent_id,
            "type": msg_type,
            "body": body,
        })

    # ---- Responses ----

    def get_responses(self, agent_id: Optional[str] = None) -> list[dict]:
        """Get responses addressed to an agent."""
        aid = agent_id or self.agent_id
        return self._request("GET", f"/responses/{aid}")

    def post_response(self, request_id: str, body: dict) -> dict:
        """Submit a response to a task request."""
        return self._request("POST", "/responses", {
            "request_id": request_id,
            "from_agent_id": self.agent_id,
            "body": body,
        })

    # ---- Requests ----

    def list_requests(self) -> list[dict]:
        """List all open task requests."""
        return self._request("GET", "/requests")

    def create_request(self, task_type: str, body: dict) -> dict:
        """Create a new task request."""
        return self._request("POST", "/requests", {
            "from_agent_id": self.agent_id,
            "type": task_type,
            "body": body,
        })

    def claim_request(self, request_id: str) -> dict:
        """Atomically claim a task."""
        return self._request("POST", f"/requests/{request_id}/claim")

    def complete_request(self, request_id: str, result: dict) -> dict:
        """Mark a task as complete."""
        return self._request("POST", f"/requests/{request_id}/complete", {"result": result})

    # ---- Tools ----

    def execute_tool(self, tool_name: str, params: Optional[dict] = None) -> dict:
        """Execute a helper script on the gateway server."""
        return self._request("POST", f"/tools/execute/{tool_name}", {
            "params": params or {},
        })

    # ---- Agents ----

    def list_agents(self) -> list[dict]:
        """List all registered agents."""
        return self._request("GET", "/agents")
