from pydantic import BaseModel
from datetime import datetime


class License(BaseModel):
    agent_id: str
    public_key: str
    permissions: list[str]
    expires_at: datetime
    created_at: datetime

    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions
