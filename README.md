# HGNICE9 VIP Verification & Admin Bot

Telegram VIP auto-verification bot with Firebase Realtime Database persistence and Railway deployment support.

## Features

- **User Flow (`/start`)**:
  - Custom emoji welcome instructions + dynamic minimum deposit amount & registration link
  - 3-step animated UID & balance check (`সার্ভার চেকিং` -> `ইউআইডি চেক` -> `ব্যালেন্স চেক`)
  - Early abort with retry prompt if hgnice9 account is not logged in
  - Downline, deposit, and minimum deposit validation (`deposit >= min_deposit`)
  - VIP join request link + `CHECK` button that approves Telegram join requests automatically
  - Permanent one-time UID lock in Firebase (`used_uids`) to prevent reuse / bypass
- **Admin Panel (`#admin-setup0909`)**:
  - Owner-only access (`OWNER_ID` / `config.json`)
  - `UID CHECK`, `STATUS` (today/yesterday team report + system configuration status), `EDIT SYSTEM`, `ACCOUNT LOGOUT`
  - `EDIT SYSTEM`: `VIP CH/GP`, `REGISTER LINK`, `DEPOSIT AMOUNT`, `BACK`
  - Auto-relogin on expired hgnice9 session using saved credentials in Firebase, with timestamped alerts sent to the Owner

## Firebase Setup (Private Rules)

1. Create a Firebase project and enable **Realtime Database**.
2. Set Realtime Database **Rules** to completely private (copy from `firebase.rules.json`):
   ```json
   {
     "rules": {
       ".read": false,
       ".write": false
     }
   }
   ```
3. Go to **Project Settings -> Service Accounts -> Generate new private key** to download the JSON key.
   - Only this Service Account key (used by `firebase-admin`) can read/write your database; public access is 100% blocked.

## Telegram VIP Channel Setup

1. Create a private invite link in your VIP channel/group with **"Request Admin Approval"** turned ON.
2. Add this bot as an **Administrator** in the VIP channel/group with the **Invite Users / Add Members** permission.
3. In the bot's Admin Panel (`#admin-setup0909`) -> `EDIT SYSTEM` -> `VIP CH/GP`, send:
   ```
   -1001234567890 | https://t.me/+YourInviteLink
   ```

## Deploy on Railway

1. Push this folder to a GitHub repository (keep `config.json` and `firebase-key.json` out of Git — `.gitignore` already excludes them).
2. Create a new Railway project from the GitHub repo.
3. Add the following **Environment Variables** in Railway:
   - `BOT_TOKEN`: Your Telegram bot token from `@BotFather`
   - `OWNER_ID`: Your numeric Telegram user ID
   - `FIREBASE_DB_URL`: Your Firebase RTDB URL (e.g. `https://your-app-default-rtdb.firebaseio.com`)
   - `FIREBASE_CREDENTIALS`: Paste the entire contents of your Firebase Service Account JSON file
4. Railway will install `requirements.txt` and run `python bot.py` automatically via `Procfile` / `railway.toml`.

## Local Run

```bash
cp config.example.json config.json
# Fill bot_token, owner_id, firebase_db_url, and place firebase-key.json in this folder
pip install -r requirements.txt
python bot.py
```
