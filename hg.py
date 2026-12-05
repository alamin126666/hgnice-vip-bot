"""
Minimal thread-safe client for the hgnice9 web API.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
import uuid

BASE = "https://api.hgnicepayapi.com/api/webapi/"
ORIGIN = "https://hgnice9.com"

_EXCLUDE = {"signature", "track", "xosoBettingData"}

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36"
)


class HGError(Exception):
    """Any non-auth failure returned by the remote API."""

    def __init__(self, message: str, code=None):
        super().__init__(message)
        self.code = code


class AuthError(HGError):
    """The session is missing, expired or rejected."""


def sign(payload: dict) -> str:
    """Reproduce the client-side MD5 request signature."""
    clean = {}
    for key in sorted(payload):
        value = payload[key]
        if value is None or value == "" or key in _EXCLUDE:
            continue
        clean[key] = value
    raw = json.dumps(clean, separators=(",", ":"), ensure_ascii=False)
    return hashlib.md5(raw.encode("utf-8")).hexdigest().upper()


def normalise_username(value: str) -> str:
    """Accept 1871074554 / 01871074554 / 8801871074554 -> 880..."""
    digits = "".join(ch for ch in (value or "") if ch.isdigit())
    if digits.startswith("880"):
        return digits
    if digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10 and digits.startswith("1"):
        return "880" + digits
    return digits


def _expiry(value, default_ttl: float = 1800.0) -> float:
    """The API returns an absolute epoch in `expiresIn`; tolerate durations."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return time.time() + default_ttl
    if number > 1_000_000_000:
        return number
    if number > 0:
        return time.time() + number
    return time.time() + default_ttl


class HGClient:
    """Thread-safe API client for hgnice9."""

    def __init__(self, username: str = "", password: str = "",
                 device_id: str = "", min_interval: float = 1.15):
        self.username = normalise_username(username)
        self.password = password
        self.device_id = device_id or uuid.uuid4().hex
        self.min_interval = min_interval
        self._lock = threading.RLock()
        self._token = ""
        self._expires_at = 0.0
        self._last_call = 0.0

    def session_state(self) -> dict:
        with self._lock:
            return {
                "token": self._token,
                "expires_at": self._expires_at,
                "username": self.username,
            }

    def token_valid(self) -> bool:
        with self._lock:
            if not self._token:
                return False
            if self._expires_at and self._expires_at - time.time() <= 30:
                return False
            return True

    def _throttle(self) -> None:
        wait = self.min_interval - (time.time() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.time()

    def _post(self, path: str, body: dict | None = None, token: str = "",
              timeout: int = 45) -> dict:
        payload = dict(body or {})
        payload["language"] = 0
        payload["random"] = uuid.uuid4().hex
        payload["signature"] = sign(payload)
        payload["timestamp"] = int(time.time())

        headers = {
            "Content-Type": "application/json;charset=UTF-8",
            "Ar-Origin": ORIGIN,
            "X-App-Type": "PC",
            "Accept": "application/json, text/plain, */*",
            "User-Agent": _UA,
        }
        if token:
            headers["Authorization"] = "Bearer " + token

        raw = json.dumps(payload, separators=(",", ":"),
                         ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(BASE + path, data=raw, method="POST")
        for key, value in headers.items():
            request.add_header(key, value)

        with self._lock:
            self._throttle()
            try:
                with urllib.request.urlopen(request, timeout=timeout) as resp:
                    text = resp.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as exc:
                if exc.code in (401, 403):
                    raise AuthError("Session expired", exc.code) from exc
                raise HGError(f"HTTP {exc.code} on {path}", exc.code) from exc
            except urllib.error.URLError as exc:
                raise HGError(f"Network error on {path}: {exc.reason}") from exc

        try:
            return json.loads(text)
        except ValueError as exc:
            raise HGError(f"Invalid JSON from {path}") from exc

    def login(self) -> dict:
        data = self._post("Login", {
            "username": self.username,
            "pwd": self.password,
            "phonetype": 0,
            "logintype": "mobile",
            "packId": "",
            "deviceId": self.device_id,
            "pixelId": "",
            "fbcId": "",
            "fbc": "",
            "fbp": "",
            "adId": "",
        })
        if data.get("code") != 0:
            raise AuthError(data.get("msg") or "Login failed",
                            data.get("code"))
        payload = data.get("data") or {}
        with self._lock:
            self._token = payload.get("token", "")
            self._expires_at = _expiry(payload.get("expiresIn"))
            self.password = ""
        return payload

    def call(self, path: str, body: dict | None = None) -> dict:
        with self._lock:
            if not self._token:
                raise AuthError("Not logged in")
            if self._expires_at and self._expires_at - time.time() <= 0:
                raise AuthError("Session expired")
            token = self._token

        data = self._post(path, body, token=token)

        if data.get("code") in (4, 22, 401, 403):
            raise AuthError(data.get("msg") or "Session expired",
                            data.get("code"))

        if data.get("code") not in (0, None):
            raise HGError(data.get("msg") or f"API error {data.get('code')}",
                          data.get("code"))
        return data
