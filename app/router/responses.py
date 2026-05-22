import json
import uuid
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter
from pydantic import BaseModel

from app.config import RESPONSES_PATH

router = APIRouter()


class PostResponse(BaseModel):
    request_id: str
    from_agent_id: str
    body: dict


@router.get("/responses/{agent_id}")
def get_responses(agent_id: str):
    """获取针对指定智能体的回复"""
    resp_dir = Path(RESPONSES_PATH)
    if not resp_dir.exists():
        return []
    result = []
    for f in resp_dir.glob("*.json"):
        data = json.loads(f.read_text())
        if data.get("to") == agent_id:
            result.append(data)
    return result


@router.post("/responses")
def post_response(body: PostResponse):
    """提交回复"""
    resp_dir = Path(RESPONSES_PATH)
    resp_dir.mkdir(parents=True, exist_ok=True)
    msg = {
        "id": str(uuid.uuid4()),
        "request_id": body.request_id,
        "from": body.from_agent_id,
        "to": None,
        "body": body.body,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    filepath = resp_dir / f"{msg['id']}.json"
    filepath.write_text(json.dumps(msg, ensure_ascii=False))
    return {"status": "ok", "id": msg["id"]}
