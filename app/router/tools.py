import sys
import importlib.util
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import TOOLS_PATH

router = APIRouter()

sys.path.insert(0, TOOLS_PATH)


class ToolExecute(BaseModel):
    params: dict = {}


@router.post("/tools/execute/{name}")
def execute_tool(name: str, body: ToolExecute):
    """执行 TOOLS/ 目录下的辅助脚本"""
    tool_file = Path(TOOLS_PATH) / f"{name}.py"
    if not tool_file.exists():
        raise HTTPException(status_code=404, detail=f"Tool '{name}' not found")

    spec = importlib.util.spec_from_file_location(name, tool_file)
    if spec is None or spec.loader is None:
        raise HTTPException(status_code=500, detail="Failed to load tool")

    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)

    if hasattr(module, "main"):
        result = module.main(**body.params)
        return {"status": "ok", "result": result}
    else:
        raise HTTPException(status_code=500, detail=f"Tool '{name}' has no main() function")
