# FF TOURNAMENT PRO

A Telegram bot for free-entry Free Fire custom tournaments. Supports Solo, Duo and Squad, player registration, schedules, room details, results and admin announcements.

## 1. Create your bot
1. Open Telegram and search for **@BotFather**.
2. Send `/newbot`, follow the prompts, and copy the bot token.
3. Keep the token private. Never post it in a group or send it to anyone.

## 2. Get your Telegram numeric user ID
Use a reputable Telegram ID helper bot, or ask your developer/hosting provider how to read your Telegram numeric ID. Add your ID to `ADMIN_IDS`.

## 3. Install and run (computer/VPS)
Requires Python 3.10 or newer.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env`, then set `BOT_TOKEN` and `ADMIN_IDS`.
For a simple local run, set environment variables in your terminal:

```bash
# macOS/Linux
export BOT_TOKEN="YOUR_TOKEN"
export ADMIN_IDS="123456789"
python bot.py
```

On Windows PowerShell:
```powershell
$env:BOT_TOKEN="YOUR_TOKEN"
$env:ADMIN_IDS="123456789"
python bot.py
```

For production, use your hosting provider's **Secrets / Environment Variables** panel. Do not commit `.env` or tokens to GitHub.

## 4. Admin commands
Send these commands to your bot from an admin Telegram account:

- `/admin` — show admin help
- `/newtournament Weekend Cup|solo|2026-12-30 7:00 PM IST|Winner recognition|48`
- `/newtournament Duo Clash|duo|2026-12-31 6:00 PM IST|Winner recognition|24`
- `/newtournament Squad War|squad|2027-01-01 8:00 PM IST|Winner recognition|12`
- `/setroom 1|123456|roompass` — publish room info for tournament 1
- `/close 1` — close registration
- `/announce Match starts in 15 minutes` — notify registered users
- `/result 1|1st: Team Alpha; 2nd: Team Bravo` — publish result
- `/registrations 1` — view registrations

Tournament modes must be `solo`, `duo`, or `squad`. Use a realistic slot count for your format.

## 5. Important notes
- This starter project is configured for **free-entry tournaments only**. It does not collect money, handle paid entry, or store payment details.
- Room details are visible to anyone who opens the Room Details menu after an admin publishes them. For private room distribution, add a verified-registration check before sharing.
- Back up `tournament.db` regularly.
- The bot uses Telegram polling; keep the process running on your host.
- This is a starter implementation. Test with a private test group before inviting players.
