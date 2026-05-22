import logging
import sys
import json
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import time

from app.config import LICENSES_PATH
from app.auth.sm2_verify import SM2Verifier
from app.middleware.auth_middleware import AuthMiddleware
from app.router import agents, inbox, responses, requests, tools

logger = logging.getLogger("agent_gateway")


def create_app() -> FastAPI:
    app = FastAPI(title="Agent Gateway", version="1.0.0")

    logger.info("Starting Agent Gateway...")

    verifier = SM2Verifier(LICENSES_PATH)
    app.add_middleware(AuthMiddleware, verifier=verifier)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(agents.router, prefix="/agent-gateway", tags=["agents"])
    app.include_router(inbox.router, prefix="/agent-gateway", tags=["inbox"])
    app.include_router(responses.router, prefix="/agent-gateway", tags=["responses"])
    app.include_router(requests.router, prefix="/agent-gateway", tags=["requests"])
    app.include_router(tools.router, prefix="/agent-gateway", tags=["tools"])

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.time()
        agent_id = getattr(request.state, "agent_id", "-")

        # 读取请求体
        body_info = "-"
        if request.method in ("POST", "PUT", "PATCH"):
            try:
                body_bytes = await request.body()
                if body_bytes:
                    try:
                        body_info = json.dumps(json.loads(body_bytes), ensure_ascii=False)
                    except Exception:
                        body_info = body_bytes.decode("utf-8", errors="replace")
            except Exception:
                pass

        response = await call_next(request)
        duration = round((time.time() - start) * 1000, 1)

        # 读取响应体
        resp_info = "-"
        try:
            resp_body = await response.body()
            if resp_body:
                try:
                    resp_info = json.dumps(json.loads(resp_body), ensure_ascii=False)
                except Exception:
                    resp_info = resp_body.decode("utf-8", errors="replace")
        except Exception:
            pass

        log_fn = logger.error if response.status_code >= 400 else logger.info
        log_fn(
            f">>> {request.method} {request.url.path} agent={agent_id} | body={body_info} | status={response.status_code} | duration={duration}ms"
        )
        log_fn(
            f"<<< response: {resp_info}"
        )

        return response

    logger.info("Agent Gateway started, listening on port 8828")

    @app.get("/agent-gateway/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()
