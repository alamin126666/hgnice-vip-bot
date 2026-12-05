#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HGNICE9 VIP Verification & Admin Console Bot.

Supports:
- Public user verification flow with animated server/UID/balance checks
- Automatic VIP channel/group join request approval + permanent UID lock
- Firebase Realtime Database persistence (private rules via Admin SDK)
- Admin panel (#admin-setup0909) with UID Check, Status, Edit System, Logout
- Auto-relogin on hgnice9 session expiration with Owner timestamp alerts
- Ready for Railway deployment
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import sys
import threading
import time
import traceback

from config import (
    ADMIN_CMD,
    day_str,
    esc,
    load_config,
    money,
    now_bd,
)
from firebase_store import BaseStore, FirebaseStore, MemoryStore
from hg import AuthError, HGClient, HGError, normalise_username
from messages import (
    ADMIN_EDIT_KB,
    ADMIN_LOGIN_KB,
    ADMIN_MAIN_KB,
    BTN_ADMIN_EDIT,
    BTN_ADMIN_LOGOUT,
    BTN_ADMIN_STATUS,
    BTN_ADMIN_UID,
    BTN_EDIT_BACK,
    BTN_EDIT_DEP,
    BTN_EDIT_REG,
    BTN_EDIT_VIP,
    admin_account_card,
    admin_auto_relogin_notice,
    admin_dashboard_text,
    admin_deposit_prompt_text,
    admin_edit_menu_text,
    admin_history_kb,
    admin_history_text,
    admin_login_pass_prompt,
    admin_login_phone_prompt,
    admin_not_in_downline_text,
    admin_reg_prompt_text,
    admin_simple_uid_kb,
    admin_status_kb,
    admin_status_text,
    admin_uid_kb,
    admin_uid_prompt_text,
    admin_uid_result_text,
    admin_vip_prompt_text,
    anim_step_1_text,
    anim_step_2_text,
    anim_step_3_text,
    user_gaddar_text,
    user_insufficient_deposit_text,
    user_no_deposit_text,
    user_not_in_downline_text,
    user_retry_kb,
    user_server_error_kb,
    user_server_error_text,
    user_success_kb,
    user_success_text,
    user_uid_prompt_kb,
    user_uid_prompt_text,
    user_vip_accepted_text,
    user_welcome_kb,
    user_welcome_text,
)
from telegram_api import Telegram, never_modified


def log(message: str) -> None:
    print(f"[{now_bd().strftime('%H:%M:%S')}] {message}", flush=True)


# --------------------------------------------------------------------------
# Session Manager (with Firebase auto-relogin & owner notifications)
# --------------------------------------------------------------------------
class HGSessionManager:
    def __init__(self, store: BaseStore, tg: Telegram, owner_id: int,
                 client_cls=HGClient):
        self.store = store
        self.tg = tg
        self.owner_id = owner_id
        self.client_cls = client_cls
        self._lock = threading.RLock()
        self._client: HGClient | None = None

    def is_logged_in(self) -> bool:
        with self._lock:
            return self._client is not None and self._client.token_valid()

    def manual_login(self, phone: str, password: str) -> dict:
        with self._lock:
            self._client = None
            client = self.client_cls(phone, password)
            client.login()
            self._client = client
            info = self._fetch_account(client)
            self.store.save_hg_account(
                phone=client.username,
                password=password,
                uid=info.get("uid"),
                nickname=str(info.get("nickname") or ""),
            )
            return info

    def logout(self) -> None:
        with self._lock:
            self._client = None
            self.store.clear_hg_account()

    def ensure_session(self, notify_auto_relogin: bool = True) -> bool:
        """Ensure an active HGClient session, auto-relogging in if saved."""
        with self._lock:
            if self._client is not None and self._client.token_valid():
                return True
            return self._try_auto_relogin(notify=notify_auto_relogin)

    def _try_auto_relogin(self, notify: bool = True) -> bool:
        account = self.store.get_hg_account()
        if not account:
            return False

        phone = str(account.get("phone") or "").strip()
        password = str(account.get("password") or "")
        if not phone or not password:
            return False

        try:
            client = self.client_cls(phone, password)
            client.login()
            self._client = client
            info = self._fetch_account(client)
            self.store.save_hg_account(
                phone=client.username,
                password=password,
                uid=info.get("uid"),
                nickname=str(info.get("nickname") or ""),
            )
            log(f"auto-relogin ok: {client.username}")
            if notify and self.owner_id:
                try:
                    self.tg.send(
                        self.owner_id,
                        admin_auto_relogin_notice(
                            client.username, info.get("uid"), ok=True
                        ),
                    )
                except Exception:
                    pass
            return True
        except Exception as exc:
            self._client = None
            log(f"auto-relogin failed: {exc}")
            if notify and self.owner_id:
                try:
                    self.tg.send(
                        self.owner_id,
                        admin_auto_relogin_notice(phone, None, ok=False,
                                                  err=str(exc)),
                    )
                except Exception:
                    pass
            return False

    @staticmethod
    def _fetch_account(client: HGClient) -> dict:
        payload = client.call("GetUserInfo", {}).get("data") or {}
        return {
            "uid": payload.get("userId"),
            "nickname": payload.get("nickName"),
            "username": payload.get("userName"),
            "amount": payload.get("amount"),
            "invite": payload.get("inviteCode"),
        }

    def call_with_relogin(self, path: str, body: dict | None = None) -> dict:
        if not self.ensure_session(notify_auto_relogin=True):
            raise AuthError("Not logged in")
        with self._lock:
            client = self._client
        if client is None:
            raise AuthError("Not logged in")

        try:
            return client.call(path, body)
        except AuthError:
            with self._lock:
                if not self._try_auto_relogin(notify=True):
                    raise
                client = self._client
            if client is None:
                raise AuthError("Not logged in")
            return client.call(path, body)

    def api_day(self, day: str | None = None, uid: int | None = None) -> dict:
        data = self.call_with_relogin("TeamDayReport", {
            "lv": -1,
            "day": day or day_str(),
            "userId": uid,
        })
        return data.get("data") or {}


# --------------------------------------------------------------------------
# Main Bot Application
# --------------------------------------------------------------------------
class VIPBot:
    def __init__(self, tg: Telegram, store: BaseStore, owner_id: int,
                 anim_delay: float = 3.0, client_cls=HGClient):
        self.tg = tg
        self.store = store
        self.owner_id = int(owner_id)
        self.anim_delay = anim_delay
        self.session = HGSessionManager(store, tg, self.owner_id,
                                        client_cls=client_cls)

        self._state_lock = threading.RLock()
        self._user_states: dict[int, str] = {}
        self._user_locks: dict[int, threading.Lock] = {}
        self._admin_state = {"mode": "idle", "phone": "", "prompt_id": None}

    def is_owner(self, user_id) -> bool:
        try:
            return int(user_id) == self.owner_id
        except (TypeError, ValueError):
            return False

    def _get_user_lock(self, user_id: int) -> threading.Lock:
        with self._state_lock:
            if user_id not in self._user_locks:
                self._user_locks[user_id] = threading.Lock()
            return self._user_locks[user_id]

    def _get_user_mode(self, user_id: int) -> str:
        with self._state_lock:
            return self._user_states.get(user_id, "idle")

    def _set_user_mode(self, user_id: int, mode: str) -> None:
        with self._state_lock:
            self._user_states[user_id] = mode

    # ------------------------------------------------------------------
    # Update Router
    # ------------------------------------------------------------------
    def dispatch(self, update: dict) -> None:
        if "chat_join_request" in update:
            self.handle_join_request(update["chat_join_request"])
        elif "message" in update:
            self.handle_message(update["message"])
        elif "callback_query" in update:
            self.handle_callback(update["callback_query"])

    def handle_join_request(self, req: dict) -> None:
        chat = req.get("chat") or {}
        from_user = req.get("from") or {}
        chat_id = chat.get("id")
        user_id = from_user.get("id")
        if chat_id is None or user_id is None:
            return
        self.store.record_join_request(chat_id, int(user_id))
        username = chat.get("username")
        if username:
            self.store.record_join_request(f"@{username}", int(user_id))
        log(f"join request recorded: chat={chat_id} user={user_id}")

    # ------------------------------------------------------------------
    # Message Handler
    # ------------------------------------------------------------------
    def handle_message(self, message: dict) -> None:
        chat = message.get("chat") or {}
        if chat.get("type") not in (None, "private"):
            return

        chat_id = chat.get("id")
        from_user = message.get("from") or {}
        user_id = from_user.get("id")
        if chat_id is None or user_id is None:
            return
        user_id = int(user_id)
        text = (message.get("text") or "").strip()

        # Hardcoded admin panel command
        if text == ADMIN_CMD:
            if not self.is_owner(user_id):
                self.tg.send(chat_id, "⛔ <b>অ্যাক্সেস অনুমোদিত নয়।</b>")
                return
            self._set_user_mode(user_id, "idle")
            self._admin_state["mode"] = "idle"
            self._send_admin_dashboard(chat_id)
            return

        # /start always resets to public user welcome flow
        if text.startswith("/start"):
            self._set_user_mode(user_id, "idle")
            if self.is_owner(user_id):
                self._admin_state["mode"] = "idle"
            self._send_user_welcome(chat_id)
            return

        # Owner / Admin interactive flows
        if self.is_owner(user_id) and self._handle_admin_message(
            chat_id, message, text
        ):
            return

        # Public user flow
        lock = self._get_user_lock(user_id)
        if not lock.acquire(blocking=False):
            self.tg.send(
                chat_id,
                "⏳ <i>আপনার আগের ইউআইডি চেক চলছে, অনুগ্রহ করে কয়েক সেকেন্ড অপেক্ষা করুন।</i>",
            )
            return
        try:
            mode = self._get_user_mode(user_id)
            if mode == "awaiting_uid":
                self._run_user_uid_check(chat_id, from_user, text)
            else:
                self._send_user_welcome(chat_id)
        finally:
            lock.release()

    # ------------------------------------------------------------------
    # Public User Flow
    # ------------------------------------------------------------------
    def _send_user_welcome(self, chat_id: int) -> None:
        settings = self.store.get_settings()
        self.tg.send(
            chat_id,
            user_welcome_text(settings.get("min_deposit", 0)),
            user_welcome_kb(settings.get("register_link", "")),
        )

    def _send_user_uid_prompt(self, chat_id: int, user_id: int) -> None:
        self._set_user_mode(user_id, "awaiting_uid")
        self.tg.send(chat_id, user_uid_prompt_text(), user_uid_prompt_kb())

    def _run_user_uid_check(self, chat_id: int, from_user: dict, raw: str) -> None:
        user_id = int(from_user["id"])
        digits = re.sub(r"\D", "", raw or "")
        if not (4 <= len(digits) <= 12):
            self.tg.send(
                chat_id,
                "⚠️ <b>সঠিক ইউআইডি প্রদান করুন!</b>\n"
                "<i>শুধুমাত্র ইংরেজি সংখ্যায় আপনার অ্যাকাউন্টের UID লিখুন।</i>\n\n"
                "উদাহরণ: <code>2301627</code>",
                user_uid_prompt_kb(),
            )
            return

        uid = int(digits)
        self._set_user_mode(user_id, "checking")

        # 1st animation: Server check (3s)
        m1 = self.tg.send(chat_id, anim_step_1_text())
        m1_id = m1["result"]["message_id"] if m1.get("ok") else None
        if self.anim_delay > 0:
            time.sleep(self.anim_delay)

        server_ok = self.session.ensure_session(notify_auto_relogin=True)
        if m1_id:
            self.tg.delete(chat_id, m1_id)

        if not server_ok:
            self._set_user_mode(user_id, "idle")
            self.tg.send(chat_id, user_server_error_text(),
                         user_server_error_kb())
            return

        # 2nd animation: UID check (3s)
        m2 = self.tg.send(chat_id, anim_step_2_text())
        m2_id = m2["result"]["message_id"] if m2.get("ok") else None
        t_start = time.monotonic()

        used_record = self.store.is_uid_used(uid)
        rows = []
        api_failed = False
        if not used_record:
            try:
                payload = self.session.api_day(uid=uid)
                rows = payload.get("list") or []
            except (AuthError, HGError) as exc:
                log(f"user uid check api error ({uid}): {exc}")
                api_failed = True

        remaining = self.anim_delay - (time.monotonic() - t_start)
        if remaining > 0:
            time.sleep(remaining)
        if m2_id:
            self.tg.delete(chat_id, m2_id)

        if api_failed:
            self._set_user_mode(user_id, "idle")
            self.tg.send(chat_id, user_server_error_text(),
                         user_server_error_kb())
            return

        # 3rd animation: Balance check (3s)
        m3 = self.tg.send(chat_id, anim_step_3_text())
        m3_id = m3["result"]["message_id"] if m3.get("ok") else None
        if self.anim_delay > 0:
            time.sleep(self.anim_delay)
        if m3_id:
            self.tg.delete(chat_id, m3_id)

        self._set_user_mode(user_id, "idle")

        # Result evaluation
        if used_record:
            self.tg.send(chat_id, user_gaddar_text())
            return

        if not rows:
            self.tg.send(chat_id, user_not_in_downline_text(),
                         user_retry_kb())
            return

        row = rows[0]
        deposit = float(row.get("rechargeAmount") or 0)
        nick_name = str(row.get("nickName") or "Member")
        settings = self.store.get_settings()
        min_dep = float(settings.get("min_deposit") or 0)

        if deposit <= 0:
            self.tg.send(
                chat_id,
                user_no_deposit_text(nick_name, uid, deposit),
                user_retry_kb(),
            )
            return

        if min_dep > 0 and deposit < min_dep:
            self.tg.send(
                chat_id,
                user_insufficient_deposit_text(nick_name, uid, deposit),
                user_retry_kb(),
            )
            return

        # Eligible -> Save pending verification & show VIP Join buttons
        self.store.save_pending_verification(user_id, {
            "uid": uid,
            "hg_nickname": nick_name,
            "deposit": deposit,
            "verified_at": now_bd().isoformat(),
        })
        self.tg.send(
            chat_id,
            user_success_text(nick_name, uid, deposit),
            user_success_kb(uid, settings.get("vip_link", "")),
        )

    # ------------------------------------------------------------------
    # Callback Handler (User + Admin)
    # ------------------------------------------------------------------
    def handle_callback(self, query: dict) -> None:
        message = query.get("message") or {}
        chat_id = (message.get("chat") or {}).get("id")
        message_id = message.get("message_id")
        from_user = query.get("from") or {}
        user_id = from_user.get("id")
        data = query.get("data", "")

        if chat_id is None or user_id is None:
            return
        user_id = int(user_id)

        # Public user callbacks
        if data == "no_reg_link":
            self.tg.answer(
                query["id"],
                "দুঃখিত! রেজিস্ট্রেশন লিংক এখনো অ্যাডমিন প্যানেল থেকে সেট করা হয়নি।",
                alert=True,
            )
            return

        if data == "no_vip_link":
            self.tg.answer(
                query["id"],
                "দুঃখিত! ভিআইপি চ্যানেল/গ্রুপ লিংক এখনো অ্যাডমিন প্যানেল থেকে সেট করা হয়নি।",
                alert=True,
            )
            return

        if data in ("user_next", "retry_uid", "server_err_ok"):
            self.tg.answer(query["id"])
            if self.is_owner(user_id):
                self._admin_state["mode"] = "idle"
            if message_id:
                self.tg.delete(chat_id, message_id)
            self._send_user_uid_prompt(chat_id, user_id)
            return

        if data == "user_cancel":
            self.tg.answer(query["id"])
            self._set_user_mode(user_id, "idle")
            if message_id:
                self.tg.delete(chat_id, message_id)
            self._send_user_welcome(chat_id)
            return

        if data.startswith("vip_check:"):
            self._handle_vip_check_callback(query, chat_id, message_id,
                                            from_user, data)
            return

        # Admin callbacks
        if not self.is_owner(user_id):
            self.tg.answer(query["id"], "⛔ অ্যাক্সেস অনুমোদিত নয়।", alert=True)
            return

        self._handle_admin_callback(query, chat_id, message_id, data)

    def _handle_vip_check_callback(self, query: dict, chat_id: int,
                                   message_id: int | None, from_user: dict,
                                   data: str) -> None:
        user_id = int(from_user["id"])
        try:
            uid = int(data.split(":", 1)[1])
        except ValueError:
            self.tg.answer(query["id"], "অবৈধ অনুরোধ।", alert=True)
            return

        settings = self.store.get_settings()
        vip_chat_id_raw = (settings.get("vip_chat_id") or "").strip()
        vip_link = (settings.get("vip_link") or "").strip()

        if not vip_chat_id_raw or not vip_link:
            self.tg.answer(
                query["id"],
                "দুঃখিত! ভিআইপি চ্যানেল/গ্রুপ এখনো অ্যাডমিন প্যানেল থেকে সেট করা হয়নি।",
                alert=True,
            )
            return

        # Prevent duplicate UID reuse
        if self.store.is_uid_used(uid):
            self.tg.answer(query["id"], "এই ইউআইডি ইতিমধ্যেই ব্যবহৃত হয়েছে!",
                           alert=True)
            if message_id:
                self.tg.delete(chat_id, message_id)
            self.tg.send(chat_id, user_gaddar_text())
            return

        target_chat = (
            int(vip_chat_id_raw)
            if re.fullmatch(r"-?\d+", vip_chat_id_raw)
            else vip_chat_id_raw
        )

        # Approve join request via Telegram Bot API
        res = self.tg.approve_join_request(target_chat, user_id)
        if not res.get("ok"):
            desc = str(res.get("description") or "")
            desc_upper = desc.upper()
            if "CHAT_ADMIN_REQUIRED" in desc_upper or "RIGHTS" in desc_upper:
                self.tg.answer(
                    query["id"],
                    "⚠️ বটকে ভিআইপি চ্যানেলে অ্যাডমিন পারমিশন দেওয়া হয়নি। অ্যাডমিনের সাথে যোগাযোগ করুন।",
                    alert=True,
                )
                if self.owner_id:
                    self.tg.send(
                        self.owner_id,
                        f"⚠️ <b>VIP চ্যানেল পারমিশন সমস্যা!</b>\n\n"
                        f"<code>{esc(desc)}</code>\n\n"
                        "<i>বটকে ভিআইপি চ্যানেলে Invite Users পারমিশনসহ অ্যাডমিন দিন।</i>",
                    )
                return

            self.tg.answer(
                query["id"],
                "আপনার জয়েন রিকোয়েস্ট এখনো পাওয়া যায়নি!\n"
                "প্রথমে 𝗩𝗜𝗣 𝗝𝗢𝗜𝗡 𝗥𝗘𝗤 বাটনে ক্লিক করে রিকোয়েস্ট পাঠান, তারপর 𝗖𝗛𝗘𝗖𝗞 চাপুন।",
                alert=True,
            )
            return

        # Approved! Permanently lock this UID in Firebase
        pending = self.store.get_pending_verification(user_id) or {}
        tg_name = " ".join(
            part for part in (
                from_user.get("first_name"),
                from_user.get("last_name"),
            ) if part
        ) or "User"
        self.store.mark_uid_used(uid, {
            "uid": uid,
            "telegram_user_id": user_id,
            "telegram_username": from_user.get("username") or "",
            "telegram_name": tg_name,
            "hg_nickname": pending.get("hg_nickname") or "",
            "deposit": float(pending.get("deposit") or 0),
            "joined_at": now_bd().isoformat(),
        })
        self.store.clear_pending_verification(user_id)
        self.store.clear_join_request(vip_chat_id_raw, user_id)

        self.tg.answer(query["id"], "✅ রিকোয়েস্ট অ্যাকসেপ্ট হয়েছে!")
        if message_id:
            self.tg.delete(chat_id, message_id)
        self.tg.send(chat_id, user_vip_accepted_text())

    # ------------------------------------------------------------------
    # Admin Panel Handlers
    # ------------------------------------------------------------------
    def _send_admin_dashboard(self, chat_id: int) -> None:
        settings = self.store.get_settings()
        hg_acc = self.store.get_hg_account()
        used_count = self.store.count_used_uids()
        logged = self.session.is_logged_in()
        self.tg.send(
            chat_id,
            admin_dashboard_text(logged, settings, hg_acc, used_count),
            ADMIN_MAIN_KB,
        )
        if not logged and not hg_acc:
            self.tg.send(
                chat_id,
                "🔐 <b>হাজিনাইস অ্যাকাউন্ট এখনো লগইন করা নেই!</b>\n"
                "<i>ইউজার ইউআইডি চেক চালু রাখতে নিচের বাটনে ক্লিক করে লগইন করুন।</i>",
                ADMIN_LOGIN_KB,
            )

    def _handle_admin_message(self, chat_id: int, message: dict,
                              text: str) -> bool:
        # Check persistent keyboard buttons first
        if text == BTN_ADMIN_UID:
            self._admin_state["mode"] = "idle"
            if not self.session.ensure_session(notify_auto_relogin=False):
                self._send_admin_login_required(chat_id)
                return True
            self._admin_state["mode"] = "admin_uid"
            self.tg.send(chat_id, admin_uid_prompt_text())
            return True

        if text == BTN_ADMIN_STATUS:
            self._admin_state["mode"] = "idle"
            self._do_admin_status(chat_id, day_offset=0)
            return True

        if text == BTN_ADMIN_EDIT:
            self._admin_state["mode"] = "idle"
            settings = self.store.get_settings()
            self.tg.send(chat_id, admin_edit_menu_text(settings), ADMIN_EDIT_KB)
            return True

        if text == BTN_ADMIN_LOGOUT:
            self._admin_state["mode"] = "idle"
            self.session.logout()
            self.tg.send(
                chat_id,
                "👋 <b>হাজিনাইস অ্যাকাউন্ট লগআউট সম্পন্ন হয়েছে</b>\n\n"
                "<i>সেশন এবং সংরক্ষিত অ্যাকাউন্ট তথ্য ডাটাবেজ থেকে মুছে ফেলা হয়েছে।</i>",
                ADMIN_LOGIN_KB,
            )
            return True

        if text == BTN_EDIT_VIP:
            self._admin_state["mode"] = "edit_vip"
            self.tg.send(chat_id, admin_vip_prompt_text())
            return True

        if text == BTN_EDIT_REG:
            self._admin_state["mode"] = "edit_reg"
            self.tg.send(chat_id, admin_reg_prompt_text())
            return True

        if text == BTN_EDIT_DEP:
            self._admin_state["mode"] = "edit_dep"
            settings = self.store.get_settings()
            self.tg.send(
                chat_id,
                admin_deposit_prompt_text(settings.get("min_deposit", 0)),
            )
            return True

        if text == BTN_EDIT_BACK:
            self._admin_state["mode"] = "idle"
            self._send_admin_dashboard(chat_id)
            return True

        # Check active admin input mode
        mode = self._admin_state.get("mode", "idle")
        if mode == "idle":
            return False

        if mode == "login_phone":
            try:
                self.tg.delete(chat_id, message["message_id"])
            except Exception:
                pass
            digits = re.sub(r"\D", "", text)
            if len(digits) < 10:
                self.tg.send(
                    chat_id,
                    "⚠️ <b>সঠিক ফোন নাম্বার দিন</b>\n"
                    "<i>কমপক্ষে ১০ সংখ্যার মোবাইল নাম্বার পাঠান।</i>",
                )
                return True
            self._admin_state["phone"] = normalise_username(digits)
            self._admin_state["mode"] = "login_password"
            prompt_id = self._admin_state.get("prompt_id")
            if prompt_id:
                self.tg.edit(chat_id, prompt_id, admin_login_pass_prompt())
            else:
                res = self.tg.send(chat_id, admin_login_pass_prompt())
                if res.get("ok"):
                    self._admin_state["prompt_id"] = res["result"]["message_id"]
            return True

        if mode == "login_password":
            if not text:
                self.tg.send(chat_id, "🔑 <i>দয়া করে পাসওয়ার্ড পাঠান।</i>")
                return True
            try:
                self.tg.delete(chat_id, message["message_id"])
            except Exception:
                pass
            phone = self._admin_state.get("phone") or ""
            prompt_id = self._admin_state.get("prompt_id")
            self._admin_state["mode"] = "idle"
            self._do_admin_login(chat_id, phone, text, prompt_id)
            return True

        if mode == "admin_uid":
            self._admin_state["mode"] = "idle"
            if not self.session.ensure_session(notify_auto_relogin=False):
                self._send_admin_login_required(chat_id)
                return True
            self._do_admin_uid_check(chat_id, text)
            return True

        if mode == "edit_vip":
            if "|" not in text:
                self.tg.send(
                    chat_id,
                    "⚠️ <b>ফরম্যাট সঠিক নয়!</b>\n\n"
                    "সঠিক নিয়ম: <code>CH/GP_ID | CH/GP LINK</code>\n"
                    "উদাহরণ: <code>-1001234567890 | https://t.me/+AbCdEfGhIjK</code>",
                )
                return True
            raw_id, raw_link = [p.strip() for p in text.split("|", 1)]
            if not (re.fullmatch(r"-?\d+", raw_id) or raw_id.startswith("@")):
                self.tg.send(
                    chat_id,
                    "⚠️ <b>চ্যানেল/গ্রুপ আইডি সঠিক নয়!</b>\n"
                    "যেমন: <code>-1001234567890</code> অথবা <code>@channel</code>",
                )
                return True
            if not (raw_link.startswith("https://") or raw_link.startswith("http://")):
                self.tg.send(
                    chat_id,
                    "⚠️ <b>চ্যানেল/গ্রুপ লিংক সঠিক নয়!</b>\n"
                    "লিংক অবশ্যই <code>https://</code> দিয়ে শুরু হতে হবে।",
                )
                return True
            self.store.update_settings(vip_chat_id=raw_id, vip_link=raw_link)
            self._admin_state["mode"] = "idle"
            self.tg.send(
                chat_id,
                "✅ <b>ভিআইপি চ্যানেল/গ্রুপ সফলভাবে সেভ করা হয়েছে!</b>\n\n"
                f"🆔 আইডি: <code>{esc(raw_id)}</code>\n"
                f"🔗 লিংক: <code>{esc(raw_link)}</code>\n\n"
                "<i>এখন 𝗦𝗧𝗔𝗧𝗨𝗦 বাটনে গিয়েও এটি দেখতে পারবেন।</i>",
                ADMIN_EDIT_KB,
            )
            return True

        if mode == "edit_reg":
            if not (text.startswith("https://") or text.startswith("http://")):
                self.tg.send(
                    chat_id,
                    "⚠️ <b>সঠিক রেজিস্ট্রেশন লিংক দিন!</b>\n"
                    "লিংক অবশ্যই <code>https://</code> অথবা <code>http://</code> দিয়ে শুরু হতে হবে।",
                )
                return True
            self.store.update_settings(register_link=text)
            self._admin_state["mode"] = "idle"
            self.tg.send(
                chat_id,
                "✅ <b>রেজিস্ট্রেশন লিংক সফলভাবে সেভ করা হয়েছে!</b>\n\n"
                f"🔗 লিংক: <code>{esc(text)}</code>\n\n"
                "<i>এখন 𝗦𝗧𝗔𝗧𝗨𝗦 বাটনে গিয়েও এটি দেখতে পারবেন।</i>",
                ADMIN_EDIT_KB,
            )
            return True

        if mode == "edit_dep":
            cleaned = re.sub(r"[^\d.]", "", text)
            try:
                amount = float(cleaned)
            except ValueError:
                amount = -1
            if amount < 0 or not cleaned:
                self.tg.send(
                    chat_id,
                    "⚠️ <b>সঠিক সংখ্যা দিন!</b>\n"
                    "উদাহরণ: <code>500</code>",
                )
                return True
            self.store.update_settings(min_deposit=amount)
            self._admin_state["mode"] = "idle"
            self.tg.send(
                chat_id,
                "✅ <b>মিনিমাম ডিপোজিট অ্যামাউন্ট সেভ করা হয়েছে!</b>\n\n"
                f"💰 মিনিমাম ডিপোজিট: <b>{money(amount)}</b>",
                ADMIN_EDIT_KB,
            )
            return True

        return False

    def _send_admin_login_required(self, chat_id: int) -> None:
        self.tg.send(
            chat_id,
            "🔐 <b>হাজিনাইস অ্যাকাউন্ট লগইন করা নেই!</b>\n\n"
            "<i>দয়া করে নিচের বাটনে ক্লিক করে আপনার অ্যাকাউন্টে লগইন করুন।</i>",
            ADMIN_LOGIN_KB,
        )

    def _do_admin_login(self, chat_id: int, phone: str, password: str,
                        prompt_id: int | None = None) -> None:
        self.tg.typing(chat_id)
        try:
            info = self.session.manual_login(phone, password)
            if prompt_id:
                self.tg.edit(chat_id, prompt_id, admin_account_card(info))
            else:
                self.tg.send(chat_id, admin_account_card(info))
            self._send_admin_dashboard(chat_id)
            log(f"admin login ok: {phone} uid={info.get('uid')}")
        except AuthError as exc:
            text = (
                "❌ <b>লগইন ব্যর্থ হয়েছে!</b>\n\n"
                f"<blockquote>{esc(exc)}</blockquote>\n\n"
                "<i>ফোন নাম্বার ও পাসওয়ার্ড চেক করে আবার চেষ্টা করুন।</i>"
            )
            if prompt_id:
                self.tg.edit(chat_id, prompt_id, text, ADMIN_LOGIN_KB)
            else:
                self.tg.send(chat_id, text, ADMIN_LOGIN_KB)
        except HGError as exc:
            text = (
                "🌐 <b>কানেকশন সমস্যা</b>\n\n"
                f"<blockquote>{esc(exc)}</blockquote>"
            )
            if prompt_id:
                self.tg.edit(chat_id, prompt_id, text, ADMIN_LOGIN_KB)
            else:
                self.tg.send(chat_id, text, ADMIN_LOGIN_KB)

    def _do_admin_status(self, chat_id: int, day_offset: int = 0,
                         message_id: int | None = None) -> None:
        day = now_bd().date() + timedelta(days=day_offset)
        title = "📊 আজকের রিপোর্ট" if day_offset == 0 else "📊 গতকালের রিপোর্ট"
        settings = self.store.get_settings()
        hg_acc = self.store.get_hg_account()
        used_count = self.store.count_used_uids()

        summary: dict = {}
        rows: list = []
        if self.session.ensure_session(notify_auto_relogin=False):
            try:
                payload = self.session.api_day(day=day.isoformat())
                summary = payload.get("data") or {}
                rows = payload.get("list") or []
            except (AuthError, HGError) as exc:
                log(f"admin status error: {exc}")

        text = admin_status_text(
            day, summary, rows, title, settings, hg_acc, used_count
        )
        markup = admin_status_kb(day_offset)
        if message_id:
            res = self.tg.edit(chat_id, message_id, text, markup)
            if not res.get("ok") and not never_modified(res):
                self.tg.send(chat_id, text, markup)
        else:
            self.tg.send(chat_id, text, markup)

    def _do_admin_uid_check(self, chat_id: int, raw: str) -> None:
        digits = re.sub(r"\D", "", raw or "")
        if not (4 <= len(digits) <= 12):
            self.tg.send(
                chat_id,
                "⚠️ <b>সঠিক ইউআইডি দিন</b>\n"
                "<i>শুধু সংখ্যা লিখুন। যেমন:</i> <code>2301627</code>",
            )
            return

        uid = int(digits)
        self.tg.typing(chat_id)
        try:
            payload = self.session.api_day(uid=uid)
            rows = payload.get("list") or []
        except AuthError:
            self._send_admin_login_required(chat_id)
            return
        except HGError as exc:
            self.tg.send(chat_id, f"⚠️ <b>API সমস্যা:</b> <code>{esc(exc)}</code>")
            return

        if not rows:
            self.tg.send(chat_id, admin_not_in_downline_text(uid),
                         admin_simple_uid_kb())
            return

        used_rec = self.store.is_uid_used(uid)
        self.tg.send(
            chat_id,
            admin_uid_result_text(uid, rows[0], used_rec),
            admin_uid_kb(uid),
        )

    def _do_admin_history(self, chat_id: int, message_id: int, uid: int) -> None:
        days = []
        name = "Member"
        base = now_bd().date()
        for index in range(7):
            day = base - timedelta(days=6 - index)
            payload = self.session.api_day(day=day.isoformat(), uid=uid)
            rows = payload.get("list") or []
            row = rows[0] if rows else {}
            if row.get("nickName"):
                name = row["nickName"]
            days.append({
                "day": day.isoformat(),
                "deposit": float(row.get("rechargeAmount") or 0),
                "bet": float(row.get("lotteryAmount") or 0),
            })

        self.tg.edit(
            chat_id,
            message_id,
            admin_history_text(uid, name, days),
            admin_history_kb(uid),
        )

    def _handle_admin_callback(self, query: dict, chat_id: int,
                               message_id: int | None, data: str) -> None:
        if data == "adm_login":
            self.tg.answer(query["id"])
            res = self.tg.edit(chat_id, message_id, admin_login_phone_prompt())
            if not res.get("ok") and not never_modified(res):
                res = self.tg.send(chat_id, admin_login_phone_prompt())
            if res.get("ok"):
                self._admin_state["prompt_id"] = res["result"]["message_id"]
            self._admin_state["mode"] = "login_phone"
            self._admin_state["phone"] = ""
            return

        self.tg.answer(query["id"])

        if data == "adm_menu":
            self._admin_state["mode"] = "idle"
            self._send_admin_dashboard(chat_id)
        elif data == "adm_uid":
            if not self.session.ensure_session(notify_auto_relogin=False):
                self._send_admin_login_required(chat_id)
                return
            self._admin_state["mode"] = "admin_uid"
            if message_id:
                self.tg.edit(chat_id, message_id, admin_uid_prompt_text())
            else:
                self.tg.send(chat_id, admin_uid_prompt_text())
        elif data.startswith("adm_status:"):
            offset = int(data.split(":", 1)[1] or 0)
            self._do_admin_status(chat_id, offset, message_id=message_id)
        elif data.startswith("adm_hist:"):
            uid = int(data.split(":", 1)[1])
            if not self.session.ensure_session(notify_auto_relogin=False):
                self._send_admin_login_required(chat_id)
                return
            if message_id:
                self._do_admin_history(chat_id, message_id, uid)


# --------------------------------------------------------------------------
# HTTP Health Server (Render Web Service + cron-job.org keep-alive)
# --------------------------------------------------------------------------
def start_health_server(port: int, status_ref: dict | None = None) -> ThreadingHTTPServer:
    """Run a tiny HTTP server on $PORT for Render health checks & cron pings."""
    state = status_ref if status_ref is not None else {"status": "starting"}

    class HealthHandler(BaseHTTPRequestHandler):
        def _send_ok(self, send_body: bool) -> None:
            payload = json.dumps(state).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if send_body:
                self.wfile.write(payload)

        def do_GET(self) -> None:
            if self.path.split("?", 1)[0] in ("/", "/health", "/ping"):
                self._send_ok(send_body=True)
            else:
                self.send_response(404)
                self.end_headers()

        def do_HEAD(self) -> None:
            if self.path.split("?", 1)[0] in ("/", "/health", "/ping"):
                self._send_ok(send_body=False)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, fmt, *args) -> None:
            # Suppress per-ping stdout spam from cron-job.org / Render probes.
            return

    server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


# --------------------------------------------------------------------------
# Boot & Long Polling
# --------------------------------------------------------------------------
def boot() -> None:
    health_state = {"status": "starting", "bot": "", "session": "initializing"}
    port_raw = os.environ.get("PORT", "").strip()
    if port_raw.isdigit():
        port = int(port_raw)
        start_health_server(port, health_state)
        log(f"health server listening on 0.0.0.0:{port}")

    cfg = load_config()
    if not cfg["bot_token"] or not cfg["owner_id"]:
        print(
            "\nMissing BOT_TOKEN or OWNER_ID.\n"
            "Set BOT_TOKEN & OWNER_ID environment variables or create config.json.\n"
        )
        sys.exit(1)

    tg = Telegram(cfg["bot_token"])
    me = tg.call("getMe")
    if not me.get("ok"):
        print("Invalid bot token or network error:", me.get("description"))
        sys.exit(1)

    store = FirebaseStore(cfg["firebase_db_url"], cfg["firebase_credentials"])
    bot = VIPBot(tg=tg, store=store, owner_id=cfg["owner_id"])

    # Auto-restore hgnice9 session on startup if credentials are saved in Firebase
    restored = bot.session.ensure_session(notify_auto_relogin=False)

    username = me["result"].get("username", "bot")
    health_state.update({
        "status": "ok",
        "bot": f"@{username}",
        "session": "restored" if restored else "not_logged_in",
    })

    print("\n  HGNICE9 VIP BOT")
    print(f"  bot      : @{username}")
    print(f"  owner id : {cfg['owner_id']}")
    print(f"  session  : {'restored' if restored else 'not logged in'}")
    print("  running  : long polling...\n", flush=True)

    offset = 0
    try:
        first = tg.call("getUpdates", offset=-1, limit=1)
        for update in first.get("result", []):
            offset = max(offset, update["update_id"] + 1)
    except Exception:
        pass

    pool = ThreadPoolExecutor(max_workers=16)

    def _safe_dispatch(upd: dict) -> None:
        try:
            bot.dispatch(upd)
        except Exception:
            log(traceback.format_exc())

    while True:
        try:
            result = tg.call(
                "getUpdates",
                offset=offset,
                limit=100,
                timeout=30,
                allowed_updates=["message", "callback_query", "chat_join_request"],
            )
        except Exception as exc:
            log(f"poll error: {exc}")
            time.sleep(3)
            continue

        if not result.get("ok"):
            desc = str(result.get("description", ""))
            if "Conflict" in desc:
                log("another instance running - retrying in 5s")
                time.sleep(5)
                continue
            log(f"getUpdates error: {desc}")
            time.sleep(3)
            continue

        for update in result.get("result", []):
            offset = max(offset, update["update_id"] + 1)
            pool.submit(_safe_dispatch, update)


def preview() -> None:
    store = MemoryStore()
    store.update_settings(
        register_link="https://hgnice9.com/#/register?invitationCode=12345",
        vip_chat_id="-1001234567890",
        vip_link="https://t.me/+ExampleInviteLink",
        min_deposit=500,
    )
    blocks = [
        ("USER WELCOME", user_welcome_text(500)),
        ("USER UID PROMPT", user_uid_prompt_text()),
        ("ANIM 1", anim_step_1_text()),
        ("ANIM 2", anim_step_2_text()),
        ("ANIM 3", anim_step_3_text()),
        ("SERVER ERROR", user_server_error_text()),
        ("USER SUCCESS", user_success_text("MemberABC", 2270588, 700)),
        ("VIP ACCEPTED", user_vip_accepted_text()),
        ("NOT IN DOWNLINE", user_not_in_downline_text()),
        ("NO DEPOSIT", user_no_deposit_text("MemberABC", 2301627, 0)),
        ("INSUFFICIENT DEPOSIT", user_insufficient_deposit_text("MemberABC", 2301627, 200)),
        ("ALREADY USED (GADDAR)", user_gaddar_text()),
        ("ADMIN DASHBOARD", admin_dashboard_text(True, store.get_settings(), {"phone": "8801871074554"}, 12)),
    ]
    for title, body in blocks:
        print("\n" + "=" * 60)
        print(f"  {title}")
        print("=" * 60)
        print(body)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        preview()
        raise SystemExit(0)
    try:
        boot()
    except KeyboardInterrupt:
        print("\nStopped.")
    except Exception:
        traceback.print_exc()
        sys.exit(1)
