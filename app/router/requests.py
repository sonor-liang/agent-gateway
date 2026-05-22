import json
import uuid
import sys
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import REQUESTS_PATH, TOOLS_PATH

sys.path.insert(0, TOOLS_PATH)

router = APIRouter()


class CreateRequest(BaseModel):
    from_agent_id: str
    type: str
    body: dict


@router.get("/requests")
def list_requests():
    """列出所有任务请求"""
    req_dir = Path(REQUESTS_PATH)
    if not req_dir.exists():
        return []
    result = []
    for f in req_dir.glob("*.json"):
        if f.name == ".gitkeep":
            continue
        result.append(json.loads(f.read_text()))
    return result


@router.post("/requests")
def create_request(body: CreateRequest):
    """创建新任务请求"""
    req_dir = Path(REQUESTS_PATH)
    req_dir.mkdir(parents=True, exist_ok=True)
    req_id = str(uuid.uuid4())
    req = {
        "id": req_id,
        "from": body.from_agent_id,
        "type": body.type,
        "body": body.body,
        "status": "open",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    filepath = req_dir / f"{req_id}.json"
    filepath.write_text(json.dumps(req, ensure_ascii=False))
    return {"status": "ok", "id": req_id}


@router.post("/requests/{req_id}/claim")
def claim_request(req_id: str, request):
    """抢占任务（原子锁）"""
    from agent_claim import claim_task
    agent_id = getattr(request.state, "agent_id", "unknown")
    ok = claim_task(req_id, agent_id, REQUESTS_PATH)
    if not ok:
        raise HTTPException(status_code=409, detail="Task already claimed or not found")
    return {"status": "ok", "agent_id": agent_id}


@router.post("/requests/{req_id}/complete")
def complete_request(req_id: str, body: dict, request):
    """完成任务"""
    from agent_complete import complete_task
    agent_id = getattr(request.state, "agent_id", "unknown")
    ok = complete_task(req_id, agent_id, body.get("result", {}), REQUESTS_PATH, RESPONSES_PATH=None)
    if not ok:
        raise HTTPException(status_code=404, detail="Task not found or not claimed by you")
    return {"status": "ok"}
