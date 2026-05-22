from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.auth.sm2_verify import SM2Verifier


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, verifier: SM2Verifier):
        super().__init__(app)
        self.verifier = verifier
        self.public_paths = {
            "/agent-gateway/docs",
            "/agent-gateway/redoc",
            "/agent-gateway/openapi.json",
            "/agent-gateway/health",
        }

    async def dispatch(self, request: Request, call_next):
        if request.url.path in self.public_paths:
            return await call_next(request)

        agent_id = request.headers.get("X-Agent-ID", "")
        timestamp = request.headers.get("X-Timestamp", "")
        signature = request.headers.get("X-Signature", "")

        if not all([agent_id, timestamp, signature]):
            return JSONResponse(
                status_code=401,
                content={"error": "Missing auth headers: X-Agent-ID, X-Timestamp, X-Signature"}
            )

        ok, err = self.verifier.verify(
            agent_id,
            timestamp,
            request.method,
            request.url.path,
            signature
        )
        if not ok:
            return JSONResponse(status_code=403, content={"error": f"Auth failed: {err}"})

        request.state.agent_id = agent_id
        return await call_next(request)
