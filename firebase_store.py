"""
Firebase Realtime Database persistence layer (Admin SDK + private rules).

All data lives under private RTDB rules (".read": false, ".write": false)
and is accessed strictly by the bot via a Firebase Service Account key.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any

from config import BASE_DIR, now_bd_str


def _safe_key(value: Any) -> str:
    return re.sub(r"[.$#\[\]/]", "_", str(value))


class BaseStore:
    """Common interface for FirebaseStore and MemoryStore."""

    def get_settings(self) -> dict:
        raise NotImplementedError

    def update_settings(self, **fields) -> dict:
        raise NotImplementedError

    def get_hg_account(self) -> dict | None:
        raise NotImplementedError

    def save_hg_account(self, phone: str, password: str,
                        uid: Any = None, nickname: str = "") -> dict:
        raise NotImplementedError

    def clear_hg_account(self) -> None:
        raise NotImplementedError

    def is_uid_used(self, uid: int) -> dict | None:
        raise NotImplementedError

    def mark_uid_used(self, uid: int, record: dict) -> None:
        raise NotImplementedError

    def count_used_uids(self) -> int:
        raise NotImplementedError

    def save_pending_verification(self, user_id: int, record: dict) -> None:
        raise NotImplementedError

    def get_pending_verification(self, user_id: int) -> dict | None:
        raise NotImplementedError

    def clear_pending_verification(self, user_id: int) -> None:
        raise NotImplementedError

    def record_join_request(self, chat_id: Any, user_id: int) -> None:
        raise NotImplementedError

    def has_join_request(self, chat_id: Any, user_id: int) -> bool:
        raise NotImplementedError

    def clear_join_request(self, chat_id: Any, user_id: int) -> None:
        raise NotImplementedError


class MemoryStore(BaseStore):
    """Thread-safe in-memory store used for tests and --preview."""

    def __init__(self):
        self._lock = threading.RLock()
        self._settings = {
            "register_link": "",
            "vip_chat_id": "",
            "vip_link": "",
            "min_deposit": 0.0,
        }
        self._hg_account: dict | None = None
        self._used_uids: dict[str, dict] = {}
        self._pending_verifications: dict[str, dict] = {}
        self._join_requests: dict[str, dict[str, dict]] = {}

    def get_settings(self) -> dict:
        with self._lock:
            return dict(self._settings)

    def update_settings(self, **fields) -> dict:
        with self._lock:
            self._settings.update(fields)
            return dict(self._settings)

    def get_hg_account(self) -> dict | None:
        with self._lock:
            return dict(self._hg_account) if self._hg_account else None

    def save_hg_account(self, phone: str, password: str,
                        uid: Any = None, nickname: str = "") -> dict:
        with self._lock:
            self._hg_account = {
                "phone": phone,
                "password": password,
                "uid": uid,
                "nickname": nickname,
                "last_login_at": now_bd_str(),
            }
            return dict(self._hg_account)

    def clear_hg_account(self) -> None:
        with self._lock:
            self._hg_account = None

    def is_uid_used(self, uid: int) -> dict | None:
        with self._lock:
            rec = self._used_uids.get(str(uid))
            return dict(rec) if rec else None

    def mark_uid_used(self, uid: int, record: dict) -> None:
        with self._lock:
            self._used_uids[str(uid)] = dict(record)

    def count_used_uids(self) -> int:
        with self._lock:
            return len(self._used_uids)

    def save_pending_verification(self, user_id: int, record: dict) -> None:
        with self._lock:
            self._pending_verifications[str(user_id)] = dict(record)

    def get_pending_verification(self, user_id: int) -> dict | None:
        with self._lock:
            rec = self._pending_verifications.get(str(user_id))
            return dict(rec) if rec else None

    def clear_pending_verification(self, user_id: int) -> None:
        with self._lock:
            self._pending_verifications.pop(str(user_id), None)

    def record_join_request(self, chat_id: Any, user_id: int) -> None:
        with self._lock:
            ck = _safe_key(chat_id)
            self._join_requests.setdefault(ck, {})[str(user_id)] = {
                "chat_id": str(chat_id),
                "user_id": int(user_id),
                "requested_at": now_bd_str(),
            }

    def has_join_request(self, chat_id: Any, user_id: int) -> bool:
        with self._lock:
            ck = _safe_key(chat_id)
            return str(user_id) in self._join_requests.get(ck, {})

    def clear_join_request(self, chat_id: Any, user_id: int) -> None:
        with self._lock:
            ck = _safe_key(chat_id)
            if ck in self._join_requests:
                self._join_requests[ck].pop(str(user_id), None)


class FirebaseStore(BaseStore):
    """Firebase Realtime Database backend using firebase-admin."""

    def __init__(self, db_url: str, cred_source: str):
        try:
            import firebase_admin
            from firebase_admin import credentials, db
        except ImportError as exc:
            raise RuntimeError(
                "firebase-admin package is required. Run: pip install firebase-admin"
            ) from exc

        if not db_url:
            raise RuntimeError(
                "FIREBASE_DB_URL (or config.json 'firebase_db_url') is required."
            )

        cred_obj = self._load_credentials(credentials, cred_source)
        if not firebase_admin._apps:
            firebase_admin.initialize_app(cred_obj, {"databaseURL": db_url})

        self._db = db
        self._lock = threading.RLock()

    @staticmethod
    def _load_credentials(credentials_mod, cred_source: str):
        source = (cred_source or "").strip()
        if source.startswith("{"):
            info = json.loads(source)
            return credentials_mod.Certificate(info)

        candidates = []
        if source:
            p = Path(source)
            candidates.append(p if p.is_absolute() else BASE_DIR / p)
        candidates.append(BASE_DIR / "firebase-key.json")

        for path in candidates:
            if path.exists():
                return credentials_mod.Certificate(str(path))

        raise RuntimeError(
            "Firebase credentials not found. Set FIREBASE_CREDENTIALS env var "
            "(JSON string or file path) or place firebase-key.json in the bot folder."
        )

    def _ref(self, path: str):
        return self._db.reference(path)

    def get_settings(self) -> dict:
        with self._lock:
            data = self._ref("system/settings").get() or {}
            return {
                "register_link": str(data.get("register_link") or ""),
                "vip_chat_id": str(data.get("vip_chat_id") or ""),
                "vip_link": str(data.get("vip_link") or ""),
                "min_deposit": float(data.get("min_deposit") or 0.0),
            }

    def update_settings(self, **fields) -> dict:
        with self._lock:
            self._ref("system/settings").update(fields)
            return self.get_settings()

    def get_hg_account(self) -> dict | None:
        with self._lock:
            data = self._ref("system/hg_account").get()
            if not isinstance(data, dict) or not data.get("phone"):
                return None
            return data

    def save_hg_account(self, phone: str, password: str,
                        uid: Any = None, nickname: str = "") -> dict:
        with self._lock:
            payload = {
                "phone": phone,
                "password": password,
                "uid": uid,
                "nickname": nickname,
                "last_login_at": now_bd_str(),
            }
            self._ref("system/hg_account").set(payload)
            return payload

    def clear_hg_account(self) -> None:
        with self._lock:
            self._ref("system/hg_account").delete()

    def is_uid_used(self, uid: int) -> dict | None:
        with self._lock:
            data = self._ref(f"used_uids/{_safe_key(uid)}").get()
            return data if isinstance(data, dict) else None

    def mark_uid_used(self, uid: int, record: dict) -> None:
        with self._lock:
            key = _safe_key(uid)
            self._ref(f"used_uids/{key}").set(record)
            self._ref(f"join_logs/{key}").set(record)

    def count_used_uids(self) -> int:
        with self._lock:
            data = self._ref("used_uids").get(shallow=True)
            return len(data) if isinstance(data, dict) else 0

    def save_pending_verification(self, user_id: int, record: dict) -> None:
        with self._lock:
            self._ref(f"pending_verifications/{_safe_key(user_id)}").set(record)

    def get_pending_verification(self, user_id: int) -> dict | None:
        with self._lock:
            data = self._ref(f"pending_verifications/{_safe_key(user_id)}").get()
            return data if isinstance(data, dict) else None

    def clear_pending_verification(self, user_id: int) -> None:
        with self._lock:
            self._ref(f"pending_verifications/{_safe_key(user_id)}").delete()

    def record_join_request(self, chat_id: Any, user_id: int) -> None:
        with self._lock:
            ck = _safe_key(chat_id)
            uk = _safe_key(user_id)
            self._ref(f"pending_join_requests/{ck}/{uk}").set({
                "chat_id": str(chat_id),
                "user_id": int(user_id),
                "requested_at": now_bd_str(),
            })

    def has_join_request(self, chat_id: Any, user_id: int) -> bool:
        with self._lock:
            ck = _safe_key(chat_id)
            uk = _safe_key(user_id)
            data = self._ref(f"pending_join_requests/{ck}/{uk}").get()
            return isinstance(data, dict)

    def clear_join_request(self, chat_id: Any, user_id: int) -> None:
        with self._lock:
            ck = _safe_key(chat_id)
            uk = _safe_key(user_id)
            self._ref(f"pending_join_requests/{ck}/{uk}").delete()
