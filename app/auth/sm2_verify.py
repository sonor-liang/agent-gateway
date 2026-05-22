import os
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from gmssl import sm2

from .license import License


class SM2Verifier:
    def __init__(self, licenses_path: str):
        self.licenses_path = Path(licenses_path)
        self._cache: dict[str, License] = {}

    def _load_license(self, agent_id: str) -> Optional[License]:
        if agent_id in self._cache:
            return self._cache[agent_id]

        license_file = self.licenses_path / f"{agent_id}.json"
        if not license_file.exists():
            return None

        data = json.loads(license_file.read_text())
        license_obj = License(
            agent_id=data["agent_id"],
            public_key=data["public_key"],
            permissions=data["permissions"],
            expires_at=datetime.fromisoformat(data["expires_at"].replace("Z", "+00:00")),
            created_at=datetime.fromisoformat(data["created_at"].replace("Z", "+00:00")),
        )
        self._cache[agent_id] = license_obj
        return license_obj

    def verify(self, agent_id: str, timestamp: str, method: str, path: str, signature: str) -> tuple[bool, Optional[str]]:
        license_obj = self._load_license(agent_id)
        if not license_obj:
            return False, "License not found"

        if license_obj.is_expired():
            return False, "License expired"

        # 防重放：检查时间戳与服务器时间差 < 5 分钟
        try:
            ts = int(timestamp)
            now = int(datetime.utcnow().timestamp())
            if abs(now - ts) > 300:
                return False, "Timestamp out of range (replay attack?)"
        except ValueError:
            return False, "Invalid timestamp format"

        # 验签
        message = f"{timestamp}{method}{path}"
        try:
            public_key = license_obj.public_key
            # gmssl SM2 验签接口：sm2.CryptSM2(public_key, None).verify(signature, message)
            sm2_crypt = sm2.CryptSM2(public_key, None)
            ok = sm2_crypt.verify(signature.encode(), message.encode())
            if not ok:
                return False, "Signature verification failed"
            return True, None
        except Exception as e:
            return False, f"Verify error: {e}"

    def get_license(self, agent_id: str) -> Optional[License]:
        return self._load_license(agent_id)
