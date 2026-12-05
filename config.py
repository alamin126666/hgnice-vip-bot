"""
Configuration, constants, custom emoji mappings, and formatting helpers.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TZ = timezone(timedelta(hours=6))  # Asia/Dhaka

# Hardcoded admin panel command
ADMIN_CMD = "#admin-setup0909"

# --------------------------------------------------------------------------
# Custom Emoji IDs (Telegram Premium Emoji)
# --------------------------------------------------------------------------
CUSTOM_EMOJIS = {
    # User flow
    "welcome": "6264510702329797113",
    "vip_rule_title": "5260293700088511294",
    "vip_rule_end": "5406745015365943482",
    "step_register": "5305763715692377402",
    "step_deposit": "5307907239380528763",
    "step_next": "5305783000095537258",
    "btn_register": "5271604874419647061",
    "uid_prompt": "5397782960512444700",
    "point_down": "6120911541689652190",
    "btn_cancel": "6294194896349699910",

    # Animation steps
    "anim_server": "4985545282113503960",
    "anim_uid": "5296368332998451546",
    "anim_balance": "6226577379372833756",

    # Errors & statuses
    "server_error": "6294104723511320119",
    "btn_ok": "6114123268568914133",
    "acc_name": "5373012449597335010",
    "acc_uid": "6242338204247139252",
    "acc_balance": "5956180995924300841",
    "success_start": "6242422377016204942",
    "success_end": "6242400030301365032",
    "btn_vip_req": "6127573285073849518",
    "btn_vip_check": "6226699395098745883",
    "not_down_start": "6264537399846507987",
    "not_down_end": "6267086316907795595",
    "btn_retry": "6266967801580231067",
    "deposit_err": "6267039884016358504",
    "gaddar_err": "6264989883241076562",

    # Admin panel
    "adm_uid_check": "5431420628978641216",
    "adm_status": "5231200819986047254",
    "adm_edit": "5334882760735598374",
    "adm_logout": "5974506040828366250",
    "adm_back": "6114123268568914133",
    "adm_example": "5264919878082509254",
}

# Standard emoji fallback IDs from v5
EMOJI_IDS = {
    "🏆": "6136231213293116410",
    "🔍": "5231012545799666522",
    "📊": "5431577498364158238",
    "🔐": "5472308992514464048",
    "🚪": "5240408207666455054",
    "🔄": "5264727218734524899",
    "📅": "5413879192267805083",
    "🏠": "5413341943398669490",
    "📱": "5407025283456835913",
    "🔑": "6239843476788223514",
    "🔒": "5296369303661067030",
    "✅": "6267008582294705964",
    "❌": "6082116940350887396",
    "🌐": "5447410659077661506",
    "👤": "5193063022226086560",
    "🆔": "6323600780783781848",
    "💰": "6267068789146260253",
    "👋": "5353027129250453493",
    "👇": "6120911541689652190",
    "👥": "5453957997418004470",
    "🟢": "5416081784641168838",
    "💵": "5409048419211682843",
    "🎁": "6269358547880908450",
    "🎲": "6071066191361746623",
    "🥇": "6265004494719816749",
    "🥈": "5447203607294265305",
    "🥉": "5453902265922376865",
    "▫️": "5388959611627779591",
    "😴": "5372923973271034075",
    "🕒": "5440621591387980068",
    "🎯": "5350460637182993292",
    "🏅": "5334644364280866007",
    "⚪": "5449562661031272450",
    "🚫": "5240241223632954241",
    "💡": "5798831858263265607",
    "ℹ️": "5334544901428229844",
    "🏁": "5411520005386806155",
    "⚠️": "6222095018358740369",
    "⛔": "5260293700088511294",
    "💥": "5276032951342088188",
    "⏳": "5386367538735104399",
}

_TG_EMOJI_RE = re.compile(r'<tg-emoji\s+emoji-id="[^"]+">(.*?)</tg-emoji>')


def tg_emoji(key_or_id: str, fallback: str = "✨") -> str:
    """Build a Telegram HTML custom emoji tag with a clean standard fallback."""
    emoji_id = CUSTOM_EMOJIS.get(key_or_id) or EMOJI_IDS.get(key_or_id) or key_or_id
    if str(emoji_id).isdigit():
        return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
    return fallback


def strip_tg_emoji(text: str) -> str:
    """Strip <tg-emoji> wrapper tags back to their plain Unicode fallback."""
    return _TG_EMOJI_RE.sub(r"\1", text)


def btn(label: str, emoji: str = "", emoji_id: str = "", **extra) -> dict:
    """Build a keyboard button with optional custom icon_custom_emoji_id."""
    data = {"text": label}
    data.update(extra)
    eid = emoji_id or CUSTOM_EMOJIS.get(emoji) or EMOJI_IDS.get(emoji)
    if eid and str(eid).isdigit():
        data["icon_custom_emoji_id"] = str(eid)
    return data


def plain_markup(markup):
    """Return a copy of markup without icon_custom_emoji_id or style."""
    if not isinstance(markup, dict):
        return markup
    clean = json.loads(json.dumps(markup))
    for key in ("keyboard", "inline_keyboard"):
        rows = clean.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows:
            for button in row:
                if isinstance(button, dict):
                    button.pop("icon_custom_emoji_id", None)
    return clean


def esc(value) -> str:
    return (
        str(value if value is not None else "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def money(value) -> str:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        number = 0.0
    if abs(number - round(number)) < 0.001:
        return f"৳{int(round(number)):,}"
    return f"৳{number:,.2f}"


def now_bd() -> datetime:
    return datetime.now(TZ)


def now_bd_str() -> str:
    return now_bd().strftime("%d %b %Y, %I:%M:%S %p (BST)")


def day_str(offset: int = 0) -> str:
    return (now_bd().date() + timedelta(days=offset)).isoformat()


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]


def pretty_date(day: date, with_weekday: bool = True) -> str:
    base = f"{day.day:02d} {MONTHS[day.month - 1]} {day.year}"
    if with_weekday:
        return f"{DAYS[day.weekday()]}, {base}"
    return base


def shorten(name: str, limit: int = 20) -> str:
    name = str(name or "Member")
    return name if len(name) <= limit else name[: limit - 1] + "…"


def safe(text: str) -> str:
    return text if len(text) <= 4000 else text[:3950] + "\n…"


def load_config() -> dict:
    """Load configuration from env vars first, then config.json."""
    cfg: dict = {}
    path = BASE_DIR / "config.json"
    if path.exists():
        try:
            cfg = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            print("Warning: config.json contains invalid JSON.")

    token = (os.environ.get("BOT_TOKEN") or cfg.get("bot_token") or "").strip()

    owner_raw = os.environ.get("OWNER_ID") or cfg.get("owner_id") or 0
    try:
        owner_id = int(str(owner_raw).strip())
    except ValueError:
        owner_id = 0

    fb_db_url = (
        os.environ.get("FIREBASE_DB_URL")
        or cfg.get("firebase_db_url")
        or ""
    ).strip()

    fb_creds = (
        os.environ.get("FIREBASE_CREDENTIALS")
        or cfg.get("firebase_credentials")
        or ""
    ).strip()

    return {
        "bot_token": token,
        "owner_id": owner_id,
        "firebase_db_url": fb_db_url,
        "firebase_credentials": fb_creds,
    }
