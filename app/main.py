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
