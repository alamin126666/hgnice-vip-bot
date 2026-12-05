"""
All user-facing and admin-facing Bengali message templates and keyboards.
"""

from __future__ import annotations

from datetime import date

from config import (
    btn,
    esc,
    money,
    now_bd,
    now_bd_str,
    pretty_date,
    safe,
    shorten,
    tg_emoji,
)

SEP = "━" * 24
SEP_SOFT = "·" * 26

# Button label constants (Unicode math sans-serif bold as requested)
BTN_ADMIN_UID = "𝗨𝗜𝗗 𝗖𝗛𝗘𝗖𝗞"
BTN_ADMIN_STATUS = "𝗦𝗧𝗔𝗧𝗨𝗦"
BTN_ADMIN_EDIT = "𝗘𝗗𝗜𝗧 𝗦𝗬𝗦𝗧𝗘𝗠"
BTN_ADMIN_LOGOUT = "𝗔𝗖𝗖𝗢𝗨𝗡𝗧 𝗟𝗢𝗚𝗢𝗨𝗧"

BTN_EDIT_VIP = "𝗩𝗜𝗣 𝗖𝗛/𝗚𝗣"
BTN_EDIT_REG = "𝗥𝗘𝗚𝗜𝗦𝗧𝗘𝗥 𝗟𝗜𝗡𝗞"
BTN_EDIT_DEP = "𝗗𝗘𝗣𝗢𝗦𝗜𝗧 𝗔𝗠𝗢𝗨𝗡𝗧"
BTN_EDIT_BACK = "𝗕𝗔𝗖𝗞"


def _is_valid_url(url: str) -> bool:
    u = (url or "").strip().lower()
    return u.startswith("https://") or u.startswith("http://")


# ==========================================================================
# USER MESSAGES & KEYBOARDS
# ==========================================================================
def user_welcome_text(min_deposit: float) -> str:
    amount_label = money(min_deposit) if float(min_deposit or 0) > 0 else "৳অ্যাডমিন নির্ধারিত"
    e_wel = tg_emoji("welcome", "👋")
    e_rule_1 = tg_emoji("vip_rule_title", "📌")
    e_rule_2 = tg_emoji("vip_rule_end", "✨")
    e_reg = tg_emoji("step_register", "🔗")
    e_dep = tg_emoji("step_deposit", "💰")
    e_nxt = tg_emoji("step_next", "✅")

    return (
        f"{e_wel} <b>আসসালামু আলাইকুম।</b> আপনাকে আমাদের <b>BOT</b> এ স্বাগতম। "
        "এখান থেকে আপনি সরাসরি আমাদের ভিআইপিতে জয়েন হতে পারবেন। কোনো ধরনের প্রবলেম ছাড়া।\n\n"
        f"<code>{SEP}</code>\n"
        f"{e_rule_1} <b>আমাদের ভিআইপিতে জয়েন হতে হলে যা করতে হবে</b> {e_rule_2}\n"
        f"<code>{SEP}</code>\n\n"
        f"{e_reg} যদি আপনি আমাদের লিংকে অ্যাকাউন্ট করে না থাকেন তাহলে নিচের বাটনে ক্লিক করে অ্যাকাউন্ট খুলে ফেলুন। "
        "আর যদি করে থাকেন তাহলে আপনাকে ধন্যবাদ।\n\n"
        f"{e_dep} যদি আপনার আমাদের লিঙ্কে অ্যাকাউন্ট খোলা শেষ হয়ে থাকে বা আগের থেকে যদি অ্যাকাউন্ট খোলা থাকে "
        f"তাহলে মিনিমাম <b>[ {esc(amount_label)} ]</b> ডিপোজিট করুন।\n\n"
        f"{e_nxt} যদি অ্যাকাউন্ট এবং ডিপোজিট করা থাকে তাহলে সরাসরি নেক্সট বাটনে চাপ দিন এবং আপনার ইউআইডি প্রদান করুন।"
    )


def user_welcome_kb(register_link: str) -> dict:
    if _is_valid_url(register_link):
        reg_btn = btn("𝗥𝗘𝗚𝗜𝗦𝗧𝗘𝗥 𝗢𝗨𝗥 𝗗𝗢𝗪𝗡", emoji="btn_register",
                      url=register_link.strip())
    else:
        reg_btn = btn("𝗥𝗘𝗚𝗜𝗦𝗧𝗘𝗥 𝗢𝗨𝗥 𝗗𝗢𝗪𝗡", emoji="btn_register",
                      callback_data="no_reg_link")

    return {
        "inline_keyboard": [
            [reg_btn],
            [btn("পরবর্তী ধাপে যাব", callback_data="user_next", style="primary")],
        ]
    }


def user_uid_prompt_text() -> str:
    e_prompt = tg_emoji("uid_prompt", "🆔")
    e_down = tg_emoji("point_down", "👇")
    return (
        f"{e_prompt} আশা করি আপনার সম্পূর্ণ কিছু কমপ্লিট হয়েছে। "
        f"দয়া করে আপনার অ্যাকাউন্টের <b>ইউআইডি</b> নিচে প্রদান করুন, "
        f"আমরা চেক করে আপনাকে জানাবো সাথে সাথে {e_down}"
    )


def user_uid_prompt_kb() -> dict:
    return {
        "inline_keyboard": [[
            btn("বাতিল করছি", emoji="btn_cancel", callback_data="user_cancel",
                style="danger")
        ]]
    }


def anim_step_1_text() -> str:
    return f"{tg_emoji('anim_server', '🌐')} <b>সার্ভার চেকিং হচ্ছে....</b>"


def anim_step_2_text() -> str:
    return f"{tg_emoji('anim_uid', '🔍')} <b>আপনার ইউআইডি চেক হচ্ছে....</b>"


def anim_step_3_text() -> str:
    return f"{tg_emoji('anim_balance', '💰')} <b>আপনার অ্যাকাউন্টের ব্যালেন্স চেক হচ্ছে....</b>"


def user_server_error_text() -> str:
    e_err = tg_emoji("server_error", "⚠️")
    return (
        f"{e_err} বর্তমানে সার্ভারটির সমস্যাজনিত কারণের জন্য আপনার ইউআইডি চেক দেওয়া হয়নি। "
        "দয়া করে কয়েক মিনিট পরে আবার চেষ্টা করুন।"
    )


def user_server_error_kb() -> dict:
    return {
        "inline_keyboard": [[
            btn("ঠিক আছে", emoji="btn_ok", callback_data="server_err_ok",
                style="primary")
        ]]
    }


def _account_info_block(nick_name: str, uid: int, balance: float) -> str:
    e_name = tg_emoji("acc_name", "👤")
    e_uid = tg_emoji("acc_uid", "🆔")
    e_bal = tg_emoji("acc_balance", "💰")
    return (
        f"{e_name} <b>ACCOUNT NAME :</b> <code>{esc(nick_name or 'Member')}</code>\n\n"
        f"{e_uid} <b>YOUR UID :</b> <code>{uid}</code>\n\n"
        f"{e_bal} <b>YOUR BALANCE :</b> <b>{money(balance)}</b>"
    )


def user_success_text(nick_name: str, uid: int, balance: float) -> str:
    e_s1 = tg_emoji("success_start", "✅")
    e_s2 = tg_emoji("success_end", "🎉")
    return (
        f"{_account_info_block(nick_name, uid, balance)}\n\n"
        f"<code>{SEP}</code>\n"
        f"{e_s1} আপনি আমাদের ডাউনে আছেন এবং আপনি ডিপোজিটও করেছেন আজকে {e_s2}"
    )


def user_success_kb(uid: int, vip_link: str) -> dict:
    if _is_valid_url(vip_link):
        vip_btn = btn(" 𝗩𝗜𝗣 𝗝𝗢𝗜𝗡 𝗥𝗘𝗤", emoji="btn_vip_req",
                      url=vip_link.strip())
    else:
        vip_btn = btn(" 𝗩𝗜𝗣 𝗝𝗢𝗜𝗡 𝗥𝗘𝗤", emoji="btn_vip_req",
                      callback_data="no_vip_link")

    return {
        "inline_keyboard": [
            [vip_btn],
            [btn("𝗖𝗛𝗘𝗖𝗞", emoji="btn_vip_check",
                 callback_data=f"vip_check:{uid}", style="success")],
        ]
    }


def user_vip_accepted_text() -> str:
    e_acc = tg_emoji("welcome", "🎉")
    return (
        f"{e_acc} <b>আপনার রিকোয়েস্টটি অ্যাকসেপ্ট করা হয়েছে।</b> "
        "এখন আপনি আমাদের ভিআইপি মেম্বার এবং আমাদের ভিআইপি চ্যানেল থেকে আপনি সিগন্যাল নিতে পারবেন, ধন্যবাদ।"
    )


def user_not_in_downline_text() -> str:
    e1 = tg_emoji("not_down_start", "🤬")
    e2 = tg_emoji("not_down_end", "🤡")
    return (
        f"{e1} কি রে ভাই বোকাচোদা।, তুই আমার ডাউনে নাই , "
        f"তুই আবার আমার ভিআইপিতে ঢুকতে চাস? হালা বোকা চোদা {e2}"
    )


def user_no_deposit_text(nick_name: str, uid: int, balance: float) -> str:
    e_err = tg_emoji("deposit_err", "❌")
    return (
        f"{_account_info_block(nick_name, uid, balance)}\n\n"
        f"<code>{SEP}</code>\n"
        f"{e_err} আপনি আমাদের ডাউনে রয়েছেন, তবে আপনি ডিপোজিট করেননি। "
        "দয়া করে ডিপোজিট করে নিন, তারপরে আবার চেষ্টা করুন।"
    )


def user_insufficient_deposit_text(nick_name: str, uid: int, balance: float) -> str:
    e_err = tg_emoji("deposit_err", "⚠️")
    return (
        f"{_account_info_block(nick_name, uid, balance)}\n\n"
        f"<code>{SEP}</code>\n"
        f"{e_err} আপনি আমাদের ডাউনে রয়েছেন এবং কি ডিপোজিট করেছেন, তার জন্য আপনাকে ধন্যবাদ। "
        "তবে আপনার একটি ভুল রয়েছে, সেটা হচ্ছে আমাদের যত টাকা ডিপোজিট করার কথা বলা হয়েছে আপনি সেটা করেননি। "
        "দয়া করে আপনার অ্যাকাউন্টে আরও কিছু টাকা যুক্ত করুন এবং যত টাকা আমরা বলেছি সেই অনুযায়ী রাখুন।"
    )


def user_retry_kb() -> dict:
    return {
        "inline_keyboard": [[
            btn("আবার চেষ্টা করব", emoji="btn_retry", callback_data="retry_uid",
                style="primary")
        ]]
    }


def user_gaddar_text() -> str:
    e_gad = tg_emoji("gaddar_err", "🚨")
    return (
        f"{e_gad} আমার সোনা, শোনো তুমি, আমাদের বটের সঙ্গে গাদ্দারি করার চেষ্টা করো না, "
        "কারণ এটি একটি প্রিমিয়াম বট, যেটার মাধ্যমে আসল গাদ্দারকে খুঁজে পাওয়া যায়।"
    )


# ==========================================================================
# ADMIN PANEL MESSAGES & KEYBOARDS (BENGALI + STYLISH DESIGN)
# ==========================================================================
ADMIN_MAIN_KB = {
    "keyboard": [
        [
            btn(BTN_ADMIN_UID, emoji="adm_uid_check", style="primary"),
            btn(BTN_ADMIN_STATUS, emoji="adm_status", style="success"),
        ],
        [
            btn(BTN_ADMIN_EDIT, emoji="adm_edit"),
        ],
        [
            btn(BTN_ADMIN_LOGOUT, emoji="adm_logout", style="danger"),
        ],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
}

ADMIN_EDIT_KB = {
    "keyboard": [
        [
            btn(BTN_EDIT_VIP, emoji="adm_edit", style="primary"),
            btn(BTN_EDIT_REG, emoji="adm_edit", style="primary"),
        ],
        [
            btn(BTN_EDIT_DEP, emoji="step_deposit", style="success"),
        ],
        [
            btn(BTN_EDIT_BACK, emoji="adm_back", style="danger"),
        ],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
}

ADMIN_LOGIN_KB = {
    "inline_keyboard": [[
        btn("অ্যাকাউন্ট লগইন করুন", emoji="🔐", callback_data="adm_login",
            style="primary")
    ]]
}


def admin_dashboard_text(logged: bool, settings: dict,
                         hg_account: dict | None, used_count: int) -> str:
    acc_status = (
        f"🟢 <b>লগইন চালু</b> (<code>{esc(hg_account.get('phone'))}</code>)"
        if logged and hg_account
        else (
            f"🟡 <b>সংরক্ষিত</b> (<code>{esc(hg_account.get('phone'))}</code>)"
            if hg_account
            else "🔴 <b>লগইন নেই</b>"
        )
    )
    vip_ok = "✅ সেট করা আছে" if settings.get("vip_link") and settings.get("vip_chat_id") else "❌ সেট করা হয়নি"
    reg_ok = "✅ সেট করা আছে" if settings.get("register_link") else "❌ সেট করা হয়নি"
    min_dep = float(settings.get("min_deposit") or 0)
    dep_ok = f"✅ <b>{money(min_dep)}</b>" if min_dep > 0 else "❌ সেট করা হয়নি"

    return (
        "👑 <b>অ্যাডমিন কন্ট্রোল প্যানেল</b>\n"
        "<i>HGNICE9 ভিআইপি ম্যানেজমেন্ট কনসোল</i>\n"
        f"<code>{SEP}</code>\n\n"
        "<blockquote>"
        f"🔐 <b>হাজিনাইস অ্যাকাউন্ট:</b> {acc_status}\n"
        f"📢 <b>ভিআইপি চ্যানেল/গ্রুপ:</b> {vip_ok}\n"
        f"🔗 <b>রেজিস্ট্রেশন লিংক:</b> {reg_ok}\n"
        f"💰 <b>মিনিমাম ডিপোজিট:</b> {dep_ok}\n"
        f"🛡 <b>ভেরিফাইড ইউআইডি:</b> <code>{used_count} টি</code>"
        "</blockquote>\n\n"
        "👇 <i>নিচের কিবোর্ড বাটন থেকে একটি অপশন বেছে নিন।</i>"
    )


def admin_login_phone_prompt() -> str:
    return (
        "🔐 <b>হাজিনাইস অ্যাকাউন্ট লগইন</b>\n"
        f"<code>{SEP}</code>\n\n"
        "📱 <b>মোবাইল নাম্বার</b>\n"
        "<i>আপনার hgnice9 অ্যাকাউন্টের ফোন নাম্বার দিন।</i>\n\n"
        "উদাহরণ: <code>01871074554</code>"
    )


def admin_login_pass_prompt() -> str:
    return (
        "🔑 <b>পাসওয়ার্ড প্রদান করুন</b>\n"
        f"<code>{SEP}</code>\n\n"
        "🔒 <i>আপনার অ্যাকাউন্টের পাসওয়ার্ড পাঠান।</i>\n"
        "<i>নিরাপত্তার জন্য মেসেজটি সাথে সাথে ডিলিট হয়ে যাবে এবং ডাটাবেজে নিরাপদে সংরক্ষিত থাকবে।</i>"
    )


def admin_account_card(info: dict) -> str:
    return (
        "✅ <b>লগইন সফল হয়েছে</b>\n"
        f"<code>{SEP}</code>\n\n"
        "<blockquote>"
        f"👤 <b>{esc(info.get('nickname') or 'Account')}</b>\n"
        f"🆔 ইউআইডি: <code>{esc(info.get('uid'))}</code>\n"
        f"📱 ফোন: <code>{esc(info.get('username'))}</code>\n"
        f"💰 ব্যালেন্স: <b>{money(info.get('amount'))}</b>"
        "</blockquote>\n\n"
        "🛡 <i>সেশন এক্সপায়ার হলে বট অটোমেটিক রিলগইন করে নেবে।</i>"
    )


def admin_auto_relogin_notice(phone: str, uid, ok: bool, err: str = "") -> str:
    ts = now_bd_str()
    if ok:
        return (
            "🔄 <b>অ্যাকাউন্ট অটো-রিলগইন সম্পন্ন হয়েছে</b>\n"
            f"<code>{SEP}</code>\n\n"
            f"📱 <b>অ্যাকাউন্ট:</b> <code>{esc(phone)}</code>\n"
            f"🆔 <b>ইউআইডি:</b> <code>{esc(uid)}</code>\n"
            f"🕒 <b>সময়:</b> <code>{esc(ts)}</code>\n\n"
            "<i>সেশন এক্সপায়ার হওয়ার কারণে আপনার অ্যাকাউন্টে পুনরায় অটোমেটিক লগইন করা হয়েছে।</i>"
        )
    return (
        "⚠️ <b>অটো-রিলগইন ব্যর্থ হয়েছে!</b>\n"
        f"<code>{SEP}</code>\n\n"
        f"📱 <b>অ্যাকাউন্ট:</b> <code>{esc(phone)}</code>\n"
        f"🕒 <b>সময়:</b> <code>{esc(ts)}</code>\n"
        f"❌ <b>কারণ:</b> <code>{esc(err)}</code>\n\n"
        "<i>দয়া করে অ্যাডমিন প্যানেল থেকে পুনরায় লগইন করুন।</i>"
    )


def admin_uid_prompt_text() -> str:
    return (
        "🎯 <b>অ্যাডমিন ইউআইডি চেক</b>\n"
        f"<code>{SEP_SOFT}</code>\n\n"
        "🆔 <b>ইউআইডি পাঠান</b>\n"
        "<i>যেই ইউআইডি চেক করতে চান সেটি নিচে লিখুন।</i>\n\n"
        "উদাহরণ: <code>2301627</code>"
    )


def admin_uid_result_text(uid: int, row: dict, used_record: dict | None) -> str:
    deposit = float(row.get("rechargeAmount") or 0)
    bet = float(row.get("lotteryAmount") or 0)
    rebate = float(row.get("rebateAmount") or 0)
    level = row.get("lv")
    level_text = f"LV{esc(level)}" if level not in (None, "") else "N/A"
    name = esc(shorten(row.get("nickName"), 22))
    state = "🟢 অ্যাক্টিভ" if row.get("userState") == 1 else "⚪ ইনঅ্যাক্টিভ"
    vip_state = (
        f"🔒 <b>ভিআইপিতে যুক্ত হয়েছে</b> (TG: <code>{esc(used_record.get('telegram_user_id'))}</code>)"
        if used_record
        else "🔓 <b>এখনো ভিআইপি জয়েন করেনি</b>"
    )

    return (
        "🎯 <b>ইউআইডি রিপোর্ট</b>\n"
        f"<code>{SEP}</code>\n\n"
        "<blockquote>"
        f"🆔 ইউআইডি: <code>{uid}</code>\n"
        f"👤 নাম: <b>{name}</b>\n"
        f"🏅 লেভেল: <code>{level_text}</code>\n"
        f"📡 অবস্থা: {state}\n"
        f"🛡 ভিআইপি স্ট্যাটাস: {vip_state}\n"
        f"📅 তারিখ: <i>{pretty_date(now_bd().date(), with_weekday=False)}</i>"
        "</blockquote>\n\n"
        "<b>📊 আজকের হিসাব</b>\n"
        f"💵 ডিপোজিট: <b>{money(deposit)}</b>\n"
        f"🎲 বেট: <code>{money(bet)}</code>\n"
        f"🎁 রিবেট: <code>{money(rebate)}</code>\n\n"
        + (
            f"✅ <b>আজ ডিপোজিট করেছে ({money(deposit)})</b>"
            if deposit > 0
            else "❌ <b>আজ কোনো ডিপোজিট নেই।</b>"
        )
    )


def admin_not_in_downline_text(uid: int) -> str:
    return (
        "🚫 <b>ডাউনলাইনে পাওয়া যায়নি</b>\n"
        f"<code>{SEP}</code>\n\n"
        f"🆔 ইউআইডি: <code>{uid}</code>\n\n"
        "<i>এই ইউআইডি আপনার টিমের (LV1–LV6) মধ্যে নেই।</i>\n"
        "💡 <i>নতুন রেজিস্ট্রেশন হলে ডাটা আপডেট হতে কয়েক মিনিট সময় লাগতে পারে।</i>"
    )


def admin_history_text(uid: int, name: str, days: list) -> str:
    lines = [f"{'DATE':<12}{'DEPOSIT':>12}{'BET':>12}"]
    total_dep = 0.0
    total_bet = 0.0
    for item in days:
        total_dep += item["deposit"]
        total_bet += item["bet"]
        lines.append(
            f"{item['day'][5:]:<12}{item['deposit']:>12.2f}{item['bet']:>12.2f}"
        )
    lines.append("-" * 36)
    lines.append(f"{'TOTAL':<12}{total_dep:>12.2f}{total_bet:>12.2f}")
    return (
        "📅 <b>৭ দিনের হিস্ট্রি</b>\n"
        f"<code>{SEP}</code>\n\n"
        f"🆔 ইউআইডি: <code>{uid}</code>\n"
        f"👤 নাম: <b>{esc(shorten(name, 18))}</b>\n\n"
        f"<pre>{esc(chr(10).join(lines))}</pre>\n\n"
        f"💵 মোট ডিপোজিট: <b>{money(total_dep)}</b>\n"
        f"🎲 মোট বেট: <b>{money(total_bet)}</b>"
    )


def admin_uid_kb(uid: int) -> dict:
    return {
        "inline_keyboard": [
            [
                btn("আবার চেক করুন", emoji="🔄", callback_data="adm_uid",
                    style="primary"),
                btn("৭ দিনের হিস্ট্রি", emoji="📅",
                    callback_data=f"adm_hist:{uid}", style="success"),
            ],
            [btn("ড্যাশবোর্ড", emoji="🏠", callback_data="adm_menu",
                 style="danger")],
        ]
    }


def admin_simple_uid_kb() -> dict:
    return {
        "inline_keyboard": [[
            btn("আবার চেক করুন", emoji="🔄", callback_data="adm_uid",
                style="primary"),
            btn("ড্যাশবোর্ড", emoji="🏠", callback_data="adm_menu",
                style="danger"),
        ]]
    }


def admin_history_kb(uid: int) -> dict:
    return {
        "inline_keyboard": [[
            btn("রিফ্রেশ", emoji="🔄", callback_data=f"adm_hist:{uid}",
                style="primary"),
            btn("ড্যাশবোর্ড", emoji="🏠", callback_data="adm_menu",
                 style="danger"),
        ]]
    }


def admin_status_text(day: date, summary: dict, rows: list, title: str,
                      settings: dict, hg_account: dict | None,
                      used_count: int) -> str:
    deposits = sorted(
        [r for r in rows if float(r.get("rechargeAmount") or 0) > 0],
        key=lambda r: float(r.get("rechargeAmount") or 0),
        reverse=True,
    )
    bettors = sum(1 for r in rows if float(r.get("lotteryAmount") or 0) > 0)
    active = sum(
        1 for r in rows
        if float(r.get("lotteryAmount") or 0) > 0
        or float(r.get("rechargeAmount") or 0) > 0
    )

    deposit_sum = float(summary.get("recahrgeAmountSum") or 0)
    deposit_cnt = int(summary.get("recahrgeCount") or 0)
    first_sum = float(summary.get("firstRecahrgeAmountSum") or 0)
    first_cnt = int(summary.get("firstRecahrgeCount") or 0)
    bet_sum = float(summary.get("betAmountSum") or 0)
    bet_cnt = int(summary.get("betCountSum") or 0)

    vip_chat_id = settings.get("vip_chat_id") or ""
    vip_link = settings.get("vip_link") or ""
    reg_link = settings.get("register_link") or ""
    min_dep = float(settings.get("min_deposit") or 0)

    vip_line = (
        f"✅ সেট করা হয়েছে (<code>{esc(vip_chat_id)}</code>)\n   🔗 <code>{esc(vip_link)}</code>"
        if vip_chat_id and vip_link
        else "❌ সেট করা হয়নি"
    )
    reg_line = (
        f"✅ সেট করা হয়েছে\n   🔗 <code>{esc(reg_link)}</code>"
        if reg_link
        else "❌ সেট করা হয়নি"
    )
    dep_line = f"✅ <b>{money(min_dep)}</b>" if min_dep > 0 else "❌ সেট করা হয়নি"
    acc_line = (
        f"✅ <code>{esc(hg_account.get('phone'))}</code>"
        if hg_account else "❌ লগইন নেই"
    )

    out = [
        f"<b>{esc(title)}</b>",
        f"<i>{pretty_date(day)}</i>",
        f"<code>{SEP}</code>",
        "",
        "<b>⚙️ সিস্টেম কনফিগারেশন স্ট্যাটাস</b>",
        "<blockquote>",
        f"🔐 <b>হাজিনাইস অ্যাকাউন্ট:</b> {acc_line}",
        f"📢 <b>ভিআইপি চ্যানেল/গ্রুপ:</b> {vip_line}",
        f"🔗 <b>রেজিস্ট্রেশন লিংক:</b> {reg_line}",
        f"💰 <b>মিনিমাম ডিপোজিট:</b> {dep_line}",
        f"🛡 <b>ভিআইপি জয়েনকৃত ইউআইডি:</b> <code>{used_count} টি</code>",
        "</blockquote>",
        "",
        "<b>👥 টিম ওভারভিউ</b>",
        f"মোট মেম্বার: <code>{len(rows)}</code>  |  🟢 অ্যাক্টিভ: <code>{active}</code>",
        "",
        "<b>💵 ডিপোজিট</b>",
        f"মোট: <b>{money(deposit_sum)}</b>  |  লেনদেন: <code>{deposit_cnt}</code>  |  ডিপোজিটর: <code>{len(deposits)}</code>",
        "",
        "<b>🎁 প্রথম ডিপোজিট</b>",
        f"মোট: <b>{money(first_sum)}</b>  |  মেম্বার: <code>{first_cnt}</code>",
        "",
        "<b>🎲 বেটিং</b>",
        f"মোট: <b>{money(bet_sum)}</b>  |  বেট সংখ্যা: <code>{bet_cnt}</code>  |  বেটর: <code>{bettors}</code>",
        "",
        "<b>🏆 শীর্ষ ডিপোজিটরস</b>",
    ]

    if deposits:
        medals = ["🥇", "🥈", "🥉"] + ["▫️"] * 7
        for index, row in enumerate(deposits[:10]):
            out.append(
                f"{medals[index]} <b>{esc(shorten(row.get('nickName'), 18))}</b>\n"
                f"🆔 <code>{esc(row.get('userID'))}</code> · 🏅 LV<code>{esc(row.get('lv'))}</code> · "
                f"💰 <b>{money(row.get('rechargeAmount'))}</b>"
            )
        if len(deposits) > 10:
            out.append(f"<i>+{len(deposits) - 10} জন আরো আছেন</i>")
    else:
        out.append("<i>😴 আজ এখন পর্যন্ত কোনো ডিপোজিট হয়নি।</i>")

    out.append("")
    out.append(f"<code>{SEP}</code>")
    out.append(f"🕒 <i>আপডেট সময়: {now_bd().strftime('%H:%M:%S')}</i>")
    return safe("\n".join(out))


def admin_status_kb(day_offset: int) -> dict:
    return {
        "inline_keyboard": [[
            btn("রিফ্রেশ", emoji="🔄", callback_data=f"adm_status:{day_offset}",
                style="primary"),
            btn("গতকাল" if day_offset == 0 else "আজকে", emoji="📅",
                callback_data=f"adm_status:{-1 if day_offset == 0 else 0}",
                style="success"),
        ]]
    }


def admin_edit_menu_text(settings: dict) -> str:
    vip_ok = "✅ সেট করা হয়েছে" if settings.get("vip_link") and settings.get("vip_chat_id") else "❌ সেট করা হয়নি"
    reg_ok = "✅ সেট করা হয়েছে" if settings.get("register_link") else "❌ সেট করা হয়নি"
    min_dep = float(settings.get("min_deposit") or 0)
    dep_ok = f"✅ {money(min_dep)}" if min_dep > 0 else "❌ সেট করা হয়নি"
    return (
        "⚙️ <b>সিস্টেম এডিট মেনু</b>\n"
        f"<code>{SEP}</code>\n\n"
        "<blockquote>"
        f"📢 <b>ভিআইপি চ্যানেল/গ্রুপ:</b> {vip_ok}\n"
        f"🔗 <b>রেজিস্ট্রেশন লিংক:</b> {reg_ok}\n"
        f"💰 <b>মিনিমাম ডিপোজিট:</b> {dep_ok}"
        "</blockquote>\n\n"
        "👇 <i>যেটি পরিবর্তন বা সেট করতে চান সেই বাটনে চাপ দিন।</i>"
    )


def admin_vip_prompt_text() -> str:
    e_down = tg_emoji("point_down", "👇")
    e_ex = tg_emoji("adm_example", "💡")
    return (
        f"<b>𝗬𝗢𝗨𝗥 𝗩𝗜𝗣 𝗖𝗛/𝗚𝗣 𝗟𝗜𝗡𝗞 𝗦𝗘𝗡𝗗</b> {e_down}\n\n"
        f"{e_ex} <b>Example --&gt;</b> <code>CH/GP_ID | CH/GP LINK</code>\n\n"
        "<i>নমুনা:</i> <code>-1001234567890 | https://t.me/+AbCdEfGhIjK</code>\n"
        "<i>মনে রাখবেন: বটকে ওই চ্যানেল/গ্রুপের অ্যাডমিন (Invite Users পারমিশন সহ) রাখতে হবে।</i>"
    )


def admin_reg_prompt_text() -> str:
    e_down = tg_emoji("point_down", "👇")
    return (
        f"<b>𝗬𝗢𝗨𝗥 𝗥𝗘𝗚𝗜𝗦𝗧𝗘𝗥 𝗟𝗜𝗡𝗞 𝗦𝗘𝗡𝗗</b> {e_down}\n\n"
        "<i>নমুনা:</i> <code>https://hgnice9.com/#/register?invitationCode=123456</code>"
    )


def admin_deposit_prompt_text(current_amount: float) -> str:
    e_down = tg_emoji("point_down", "👇")
    cur = money(current_amount) if float(current_amount or 0) > 0 else "সেট করা হয়নি"
    return (
        f"<b>𝗠𝗜𝗡𝗜𝗠𝗨𝗠 𝗗𝗘𝗣𝗢𝗦𝗜𝗧 𝗔𝗠𝗢𝗨𝗡𝗧 𝗦𝗘𝗡𝗗</b> {e_down}\n\n"
        f"💰 বর্তমান অ্যামাউন্ট: <b>{cur}</b>\n"
        "<i>শুধু সংখ্যা পাঠান। যেমন:</i> <code>500</code>"
    )
