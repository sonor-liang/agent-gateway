import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import AGENTS_PATH

router = APIRouter()


class AgentRegister(BaseModel):
    agent_id: str
    capabilities: list[str] = []


@router.get("/agents")
def list_agents():
    """列出所有已注册智能体"""
    agents_dir = Path(AGENTS_PATH)
    if not agents_dir.exists():
        return []
    result = []
    for f in agents_dir.glob("*.json"):
        result.append(json.loads(f.read_text()))
    return result


@router.post("/agents/register")
def register_agent(body: AgentRegister):
    """注册新智能体（仅内部使用）"""
    agent_file = Path(AGENTS_PATH) / f"{body.agent_id}.json"
    data = {
        "agent_id": body.agent_id,
        "capabilities": body.capabilities,
        "status": "idle",
        "version": "1.0"
    }
    agent_file.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return {"status": "ok", "agent_id": body.agent_id}
