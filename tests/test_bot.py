import json
import sys
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot import VIPBot, start_health_server
from config import ADMIN_CMD
from firebase_store import MemoryStore
from hg import AuthError
from messages import (
    BTN_ADMIN_EDIT,
    BTN_ADMIN_LOGOUT,
    BTN_ADMIN_STATUS,
    BTN_ADMIN_UID,
    BTN_EDIT_BACK,
    BTN_EDIT_DEP,
    BTN_EDIT_REG,
    BTN_EDIT_VIP,
)


class FakeTelegram:
    def __init__(self):
        self.sent = []
        self.edited = []
        self.deleted = []
        self.answers = []
        self.approved = []
        self.pending_approvals = set()
        self._next_msg_id = 100

    def _alloc_id(self):
        self._next_msg_id += 1
        return self._next_msg_id

    def send(self, chat_id, text, markup=None, preview=False):
        mid = self._alloc_id()
        item = {"chat_id": chat_id, "message_id": mid, "text": text, "markup": markup}
        self.sent.append(item)
        return {"ok": True, "result": {"message_id": mid}}

    def edit(self, chat_id, message_id, text, markup=None):
        self.edited.append({
            "chat_id": chat_id, "message_id": message_id,
            "text": text, "markup": markup,
        })
        return {"ok": True, "result": {"message_id": message_id}}

    def delete(self, chat_id, message_id):
        self.deleted.append({"chat_id": chat_id, "message_id": message_id})
        return {"ok": True, "result": True}

    def answer(self, callback_id, text=None, alert=False):
        self.answers.append({
            "callback_id": callback_id, "text": text, "alert": alert,
        })
        return {"ok": True}

    def typing(self, chat_id):
        return {"ok": True}

    def approve_join_request(self, chat_id, user_id):
        if (str(chat_id), int(user_id)) in self.pending_approvals:
            self.pending_approvals.discard((str(chat_id), int(user_id)))
            self.approved.append((str(chat_id), int(user_id)))
            return {"ok": True, "result": True}
        return {"ok": False, "description": "Bad Request: HIDE_REQUESTER_MISSING"}


class FakeHGClient:
    """Configurable mock HGClient for deterministic tests."""

    login_calls = 0
    force_expired_on_call = False
    downline_rows = {}
    team_summary = {
        "recahrgeAmountSum": 1500.0,
        "recahrgeCount": 2,
        "firstRecahrgeAmountSum": 500.0,
        "firstRecahrgeCount": 1,
        "betAmountSum": 2000.0,
        "betCountSum": 5,
    }

    def __init__(self, username="", password="", **_kwargs):
        self.username = username
        self.password = password
        self._valid = False

    def token_valid(self):
        return self._valid

    def login(self):
        FakeHGClient.login_calls += 1
        if self.password == "badpass":
            raise AuthError("Invalid password")
        self._valid = True
        self.password = ""
        return {"token": "fake-token", "expiresIn": 3600}

    def call(self, path, body=None):
        if not self._valid:
            raise AuthError("Not logged in")
        if path == "GetUserInfo":
            return {
                "code": 0,
                "data": {
                    "userId": 999999,
                    "nickName": "ADMIN_ACC",
                    "userName": self.username,
                    "amount": 1250.5,
                },
            }
        if path == "TeamDayReport":
            if FakeHGClient.force_expired_on_call:
                FakeHGClient.force_expired_on_call = False
                self._valid = False
                raise AuthError("Session expired")
            uid = (body or {}).get("userId")
            if uid is not None:
                rows = FakeHGClient.downline_rows.get(int(uid), [])
                return {"code": 0, "data": {"data": {}, "list": rows}}
            all_rows = []
            for rlist in FakeHGClient.downline_rows.values():
                all_rows.extend(rlist)
            return {
                "code": 0,
                "data": {"data": FakeHGClient.team_summary, "list": all_rows},
            }
        raise ValueError(f"Unexpected API path: {path}")


def msg_update(user_id, text, msg_id=1):
    return {
        "message": {
            "message_id": msg_id,
            "chat": {"id": user_id, "type": "private"},
            "from": {"id": user_id, "first_name": "Test", "username": "testuser"},
            "text": text,
        }
    }


def cb_update(user_id, data, msg_id=101, cb_id="cb1"):
    return {
        "callback_query": {
            "id": cb_id,
            "from": {"id": user_id, "first_name": "Test", "username": "testuser"},
            "message": {
                "message_id": msg_id,
                "chat": {"id": user_id, "type": "private"},
            },
            "data": data,
        }
    }


class TestVIPBot(unittest.TestCase):
    def setUp(self):
        FakeHGClient.login_calls = 0
        FakeHGClient.force_expired_on_call = False
        FakeHGClient.downline_rows = {
            1001: [{"userID": 1001, "nickName": "NoDepUser", "lv": 1,
                    "rechargeAmount": 0.0, "lotteryAmount": 0.0, "rebateAmount": 0.0, "userState": 1}],
            1002: [{"userID": 1002, "nickName": "LowDepUser", "lv": 1,
                    "rechargeAmount": 300.0, "lotteryAmount": 100.0, "rebateAmount": 1.0, "userState": 1}],
            1003: [{"userID": 1003, "nickName": "GoodUser", "lv": 1,
                    "rechargeAmount": 700.0, "lotteryAmount": 500.0, "rebateAmount": 5.0, "userState": 1}],
        }
        self.owner_id = 8232595777
        self.user_id = 555001
        self.other_user_id = 555002
        self.tg = FakeTelegram()
        self.store = MemoryStore()
        self.bot = VIPBot(
            tg=self.tg,
            store=self.store,
            owner_id=self.owner_id,
            anim_delay=0.0,
            client_cls=FakeHGClient,
        )

    def _login_admin(self):
        self.bot.dispatch(msg_update(self.owner_id, ADMIN_CMD))
        self.bot.dispatch(cb_update(self.owner_id, "adm_login"))
        self.bot.dispatch(msg_update(self.owner_id, "01871074554", msg_id=10))
        self.bot.dispatch(msg_update(self.owner_id, "secret123", msg_id=11))

    def _setup_admin_settings(self):
        self.bot.dispatch(msg_update(self.owner_id, ADMIN_CMD))
        self.bot.dispatch(msg_update(self.owner_id, BTN_ADMIN_EDIT))
        self.bot.dispatch(msg_update(self.owner_id, BTN_EDIT_VIP))
        self.bot.dispatch(msg_update(self.owner_id, "-1001234567890 | https://t.me/+VipInvite"))
        self.bot.dispatch(msg_update(self.owner_id, BTN_EDIT_REG))
        self.bot.dispatch(msg_update(self.owner_id, "https://hgnice9.com/#/register?code=99"))
        self.bot.dispatch(msg_update(self.owner_id, BTN_EDIT_DEP))
        self.bot.dispatch(msg_update(self.owner_id, "500"))
        self.bot.dispatch(msg_update(self.owner_id, BTN_EDIT_BACK))

    def test_non_owner_blocked_from_admin(self):
        self.bot.dispatch(msg_update(self.user_id, ADMIN_CMD))
        self.assertIn("অ্যাক্সেস অনুমোদিত নয়", self.tg.sent[-1]["text"])

    def test_server_not_logged_in_stops_animation(self):
        self.bot.dispatch(msg_update(self.user_id, "/start"))
        self.bot.dispatch(cb_update(self.user_id, "user_next", msg_id=self.tg.sent[-1]["message_id"]))
        self.tg.sent.clear()
        self.bot.dispatch(msg_update(self.user_id, "1003"))

        texts = [m["text"] for m in self.tg.sent]
        self.assertEqual(len(texts), 2)
        self.assertIn("সার্ভার চেকিং হচ্ছে", texts[0])
        self.assertIn("বর্তমানে সার্ভারটির সমস্যাজনিত কারণের জন্য", texts[1])
        # Clicking ঠিক আছে returns to UID prompt
        self.bot.dispatch(cb_update(self.user_id, "server_err_ok", msg_id=self.tg.sent[-1]["message_id"]))
        self.assertIn("অ্যাকাউন্টের <b>ইউআইডি</b> নিচে প্রদান করুন", self.tg.sent[-1]["text"])

    def test_user_cancel_returns_to_start(self):
        self.bot.dispatch(msg_update(self.user_id, "/start"))
        self.bot.dispatch(cb_update(self.user_id, "user_next", msg_id=self.tg.sent[-1]["message_id"]))
        self.bot.dispatch(cb_update(self.user_id, "user_cancel", msg_id=self.tg.sent[-1]["message_id"]))
        self.assertIn("আসসালামু আলাইকুম", self.tg.sent[-1]["text"])

    def test_full_user_flows_and_duplicate_uid_lock(self):
        self._login_admin()
        self._setup_admin_settings()

        # Welcome shows configured ৳500 & register URL
        self.tg.sent.clear()
        self.bot.dispatch(msg_update(self.user_id, "/start"))
        self.assertIn("৳500", self.tg.sent[-1]["text"])
        self.assertEqual(
            self.tg.sent[-1]["markup"]["inline_keyboard"][0][0]["url"],
            "https://hgnice9.com/#/register?code=99",
        )

        # 1) Not in downline
        self.bot.dispatch(cb_update(self.user_id, "user_next", msg_id=self.tg.sent[-1]["message_id"]))
        self.tg.sent.clear()
        self.bot.dispatch(msg_update(self.user_id, "999999"))
        texts = [m["text"] for m in self.tg.sent]
        self.assertEqual(len(texts), 4)  # 3 animations + result
        self.assertIn("তুই আমার ডাউনে নাই", texts[3])

        # 2) In downline, 0 deposit
        self.bot.dispatch(cb_update(self.user_id, "retry_uid", msg_id=self.tg.sent[-1]["message_id"]))
        self.tg.sent.clear()
        self.bot.dispatch(msg_update(self.user_id, "1001"))
        self.assertIn("তবে আপনি ডিপোজিট করেননি", self.tg.sent[-1]["text"])

        # 3) In downline, deposit < min_deposit (300 < 500)
        self.bot.dispatch(cb_update(self.user_id, "retry_uid", msg_id=self.tg.sent[-1]["message_id"]))
        self.tg.sent.clear()
        self.bot.dispatch(msg_update(self.user_id, "1002"))
        self.assertIn("যত টাকা ডিপোজিট করার কথা বলা হয়েছে আপনি সেটা করেননি", self.tg.sent[-1]["text"])
        self.assertEqual(
            self.tg.sent[-1]["markup"]["inline_keyboard"][0][0]["callback_data"],
            "retry_uid",
        )

        # 4) In downline, deposit >= min_deposit (700 >= 500)
        self.bot.dispatch(cb_update(self.user_id, "retry_uid", msg_id=self.tg.sent[-1]["message_id"]))
        self.tg.sent.clear()
        self.bot.dispatch(msg_update(self.user_id, "1003"))
        res_msg = self.tg.sent[-1]
        self.assertIn("আপনি আমাদের ডাউনে আছেন এবং আপনি ডিপোজিটও করেছেন আজকে", res_msg["text"])
        self.assertEqual(
            res_msg["markup"]["inline_keyboard"][0][0]["url"],
            "https://t.me/+VipInvite",
        )

        # Clicking CHECK before join request fails with alert
        self.bot.dispatch(cb_update(self.user_id, "vip_check:1003", msg_id=res_msg["message_id"], cb_id="chk1"))
        self.assertTrue(self.tg.answers[-1]["alert"])
        self.assertIsNone(self.store.is_uid_used(1003))

        # User sends join request -> Telegram sends chat_join_request -> CHECK succeeds
        self.bot.dispatch({
            "chat_join_request": {
                "chat": {"id": -1001234567890},
                "from": {"id": self.user_id, "first_name": "Good"},
            }
        })
        self.tg.pending_approvals.add(("-1001234567890", self.user_id))
        self.bot.dispatch(cb_update(self.user_id, "vip_check:1003", msg_id=res_msg["message_id"], cb_id="chk2"))
        self.assertIn(("-1001234567890", self.user_id), self.tg.approved)
        self.assertIn("আপনার রিকোয়েস্টটি অ্যাকসেপ্ট করা হয়েছে", self.tg.sent[-1]["text"])
        self.assertIsNotNone(self.store.is_uid_used(1003))

        # 5) Another user tries to reuse UID 1003 -> Gaddar error!
        self.bot.dispatch(msg_update(self.other_user_id, "/start"))
        self.bot.dispatch(cb_update(self.other_user_id, "user_next", msg_id=self.tg.sent[-1]["message_id"]))
        self.tg.sent.clear()
        self.bot.dispatch(msg_update(self.other_user_id, "1003"))
        self.assertIn("আমাদের বটের সঙ্গে গাদ্দারি করার চেষ্টা করো না", self.tg.sent[-1]["text"])

    def test_auto_relogin_notifies_owner_and_succeeds(self):
        self._login_admin()
        self._setup_admin_settings()
        # Simulate expired token in memory while credentials remain in Firebase
        self.bot.session._client._valid = False
        self.tg.sent.clear()

        self.bot.dispatch(msg_update(self.user_id, "/start"))
        self.bot.dispatch(cb_update(self.user_id, "user_next", msg_id=self.tg.sent[-1]["message_id"]))
        self.bot.dispatch(msg_update(self.user_id, "1003"))

        owner_msgs = [m["text"] for m in self.tg.sent if m["chat_id"] == self.owner_id]
        self.assertTrue(any("অটো-রিলগইন সম্পন্ন হয়েছে" in t for t in owner_msgs))
        user_msgs = [m["text"] for m in self.tg.sent if m["chat_id"] == self.user_id]
        self.assertTrue(any("আপনি আমাদের ডাউনে আছেন" in t for t in user_msgs))

    def test_admin_status_and_logout_clears_credentials(self):
        self._login_admin()
        self._setup_admin_settings()
        self.tg.sent.clear()

        self.bot.dispatch(msg_update(self.owner_id, BTN_ADMIN_STATUS))
        status_msg = self.tg.sent[-1]["text"]
        self.assertIn("https://t.me/+VipInvite", status_msg)
        self.assertIn("https://hgnice9.com/#/register?code=99", status_msg)
        self.assertIn("৳500", status_msg)

        # Logout clears session & Firebase credentials
        self.bot.dispatch(msg_update(self.owner_id, BTN_ADMIN_LOGOUT))
        self.assertIsNone(self.store.get_hg_account())
        self.assertFalse(self.bot.session.is_logged_in())

    def test_health_server_for_render_and_cron_job(self):
        state = {"status": "ok", "bot": "@testbot"}
        srv = start_health_server(0, state)
        try:
            port = srv.server_address[1]
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body["status"], "ok")
                self.assertEqual(body["bot"], "@testbot")

            req_head = urllib.request.Request(f"http://127.0.0.1:{port}/", method="HEAD")
            with urllib.request.urlopen(req_head, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
