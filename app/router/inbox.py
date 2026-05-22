import json
import uuid
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.config import INBOX_PATH

router = APIRouter()


class BroadcastRequest(BaseModel):
    from_agent_id: str
    type: str
    body: str


@router.get("/inbox/{agent_id}")
def get_inbox(agent_id: str):
    """获取发给指定智能体的广播消息"""
    inbox_dir = Path(INBOX_PATH)
    if not inbox_dir.exists():
        return []
    result = []
    for f in inbox_dir.glob("*.json"):
        data = json.loads(f.read_text())
        if data.get("to") == agent_id or data.get("to") is None:
            result.append(data)
    return result


@router.post("/inbox/broadcast")
def broadcast(body: BroadcastRequest, request: Request):
    """广播消息到 inbox"""
    inbox_dir = Path(INBOX_PATH)
    inbox_dir.mkdir(parents=True, exist_ok=True)
    msg = {
        "id": str(uuid.uuid4()),
        "from": body.from_agent_id,
        "to": None,
        "type": body.type,
        "body": body.body,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    filepath = inbox_dir / f"{msg['id']}.json"
    filepath.write_text(json.dumps(msg, ensure_ascii=False))
    return {"status": "ok", "id": msg["id"]}
