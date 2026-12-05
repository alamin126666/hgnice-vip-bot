"""
Lightweight Telegram Bot API client using only the Python standard library.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from config import plain_markup, strip_tg_emoji


def custom_emoji_failed(result) -> bool:
    """True when Telegram rejects custom emoji or button icon metadata."""
    if not isinstance(result, dict) or result.get("ok"):
        return False
    description = str(result.get("description", "")).lower()
    return (
        "custom emoji" in description
        or "custom_emoji" in description
        or "tg-emoji" in description
        or "emoji_id" in description
    )


def never_modified(result) -> bool:
    return (
        isinstance(result, dict)
        and not result.get("ok", False)
        and "not modified" in str(result.get("description", "")).lower()
    )


class Telegram:
    def __init__(self, token: str):
        self.base = f"https://api.telegram.org/bot{token}/"

    def call(self, method: str, _http_timeout: int = 45, **params) -> dict:
        data = json.dumps(params).encode("utf-8")
        req = urllib.request.Request(
            self.base + method,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=_http_timeout) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                return json.loads(body)
            except ValueError:
                return {"ok": False, "error_code": exc.code, "description": body}
        except urllib.error.URLError as exc:
            return {"ok": False, "description": f"Network error: {exc.reason}"}

    def send(self, chat_id, text: str, markup=None, preview: bool = False) -> dict:
        params = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": not preview,
        }
        if markup is not None:
            params["reply_markup"] = markup
        result = self.call("sendMessage", **params)
        if custom_emoji_failed(result):
            params["text"] = strip_tg_emoji(text)
            if "reply_markup" in params:
                params["reply_markup"] = plain_markup(params["reply_markup"])
            result = self.call("sendMessage", **params)
        return result

    def edit(self, chat_id, message_id: int, text: str, markup=None) -> dict:
        params = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if markup is not None:
            params["reply_markup"] = markup
        result = self.call("editMessageText", **params)
        if custom_emoji_failed(result):
            params["text"] = strip_tg_emoji(text)
            if "reply_markup" in params:
                params["reply_markup"] = plain_markup(params["reply_markup"])
            result = self.call("editMessageText", **params)
        return result

    def delete(self, chat_id, message_id: int) -> dict:
        return self.call("deleteMessage", chat_id=chat_id, message_id=message_id)

    def answer(self, callback_id: str, text: str | None = None,
               alert: bool = False) -> dict:
        params: dict = {"callback_query_id": callback_id}
        if text:
            params["text"] = text
            params["show_alert"] = alert
        return self.call("answerCallbackQuery", **params)

    def typing(self, chat_id) -> dict:
        return self.call("sendChatAction", chat_id=chat_id, action="typing")

    def approve_join_request(self, chat_id, user_id: int) -> dict:
        return self.call(
            "approveChatJoinRequest",
            chat_id=chat_id,
            user_id=user_id,
        )

    def get_chat_member(self, chat_id, user_id: int) -> dict:
        return self.call("getChatMember", chat_id=chat_id, user_id=user_id)
