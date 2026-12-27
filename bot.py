import os
import asyncio
import logging
from datetime import datetime
from pathlib import Path

import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DB_PATH = os.getenv("DB_PATH", "tournament.db")

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()
user_steps = {}

MODES = {"solo": "Solo", "duo": "Duo", "squad": "Squad"}

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS tournaments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            mode TEXT NOT NULL,
            match_time TEXT NOT NULL,
            prize TEXT NOT NULL,
            slots INTEGER NOT NULL,
            room_id TEXT DEFAULT '',
            room_password TEXT DEFAULT '',
            status TEXT DEFAULT 'open'
        );
        CREATE TABLE IF NOT EXISTS registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tournament_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            player_name TEXT NOT NULL,
            ff_uid TEXT NOT NULL,
            team_name TEXT DEFAULT '',
            roster TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            UNIQUE(tournament_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS winners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tournament_id INTEGER NOT NULL,
            result_text TEXT NOT NULL
        );
        """)
        await db.commit()

def main_menu():
    kb = InlineKeyboardBuilder()
    for text, data in [
        ("🏆 Tournaments", "tournaments"),
        ("📝 Register", "register"),
        ("📅 Match Schedule", "schedule"),
        ("🔑 Room Details", "rooms"),
        ("📊 Leaderboard / Winners", "winners"),
        ("📜 Rules", "rules"),
        ("🆘 Support", "support"),
    ]:
        kb.button(text=text, callback_data=data)
    kb.adjust(2, 2, 1, 1, 1)
    return kb.as_markup()

def back_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Main Menu", callback_data="home")
    return kb.as_markup()

async def get_open_tournaments():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM tournaments WHERE status='open' ORDER BY id DESC")
        return await cur.fetchall()

async def tournament_text(t):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM registrations WHERE tournament_id=?", (t["id"],))
        count = (await cur.fetchone())[0]
    return (
        f"<b>🏆 {t['title']}</b>\\n"
        f"🆔 ID: <code>{t['id']}</code>\\n"
        f"🎮 Mode: {t['mode']}\\n"
        f"📅 Time: {t['match_time']}\\n"
        f"🎁 Prize info: {t['prize']}\\n"
        f"👥 Slots: {count}/{t['slots']}\\n"
        f"🟢 Status: {t['status'].upper()}"
    )

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "🔥 <b>FF TOURNAMENT PRO</b>\\n"
        "<i>Premium Black & Gold Tournament Hub</i>\\n\\n"
        "স্বাগতম! এখানে Solo, Duo ও Squad Free-entry Tournament-এর তথ্য এবং রেজিস্ট্রেশন পাবেন।",
        reply_markup=main_menu()
    )

@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "<b>Player Commands</b>\\n/start — Main menu\\n/help — Help\\n\\n"
        "<b>Admin Commands</b>\\n/admin\\n/newtournament title|mode|time|prize info|slots\\n"
        "/setroom tournament_id|room_id|password\\n"
        "/close tournament_id\\n/announce message\\n/result tournament_id|result text"
    )

@dp.callback_query(F.data == "home")
async def home(call: CallbackQuery):
    await call.message.edit_text("🔥 <b>FF TOURNAMENT PRO</b>\\nChoose an option:", reply_markup=main_menu())
    await call.answer()

@dp.callback_query(F.data == "tournaments")
async def tournaments(call: CallbackQuery):
    rows = await get_open_tournaments()
    if not rows:
        text = "এখন কোনো Open Tournament নেই। পরে আবার দেখুন।"
    else:
        text = "\n\n".join([await tournament_text(t) for t in rows])
    await call.message.edit_text("🏆 <b>OPEN TOURNAMENTS</b>\n\n" + text, reply_markup=back_menu())
    await call.answer()

@dp.callback_query(F.data == "register")
async def register_start(call: CallbackQuery):
    rows = await get_open_tournaments()
    if not rows:
        await call.answer("এখন রেজিস্ট্রেশনের জন্য কোনো টুর্নামেন্ট নেই।", show_alert=True)
        return
    kb = InlineKeyboardBuilder()
    for t in rows:
        kb.button(text=f"#{t['id']} · {t['title']} ({t['mode']})", callback_data=f"join:{t['id']}")
    kb.button(text="⬅️ Main Menu", callback_data="home")
    kb.adjust(1)
    await call.message.edit_text("যে Tournament-এ যোগ দিতে চাও সেটি বেছে নাও:", reply_markup=kb.as_markup())
    await call.answer()

@dp.callback_query(F.data.startswith("join:"))
async def join_tournament(call: CallbackQuery):
    tid = int(call.data.split(":")[1])
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM tournaments WHERE id=? AND status='open'", (tid,))
        t = await cur.fetchone()
        if not t:
            await call.answer("Tournament পাওয়া যাচ্ছে না বা বন্ধ।", show_alert=True)
            return
        cur = await db.execute("SELECT COUNT(*) FROM registrations WHERE tournament_id=?", (tid,))
        count = (await cur.fetchone())[0]
        if count >= t["slots"]:
            await call.answer("সব Slot পূর্ণ।", show_alert=True)
            return
        cur = await db.execute("SELECT id FROM registrations WHERE tournament_id=? AND user_id=?", (tid, call.from_user.id))
        if await cur.fetchone():
            await call.answer("তুমি ইতিমধ্যে Register করেছ।", show_alert=True)
            return
    user_steps[call.from_user.id] = {"step": "player_name", "tid": tid}
    await call.message.answer("তোমার In-game Player Name পাঠাও:")
    await call.answer()

@dp.message()
async def collect_registration(message: Message):
    state = user_steps.get(message.from_user.id)
    if not state:
        return
    step = state["step"]
    if step == "player_name":
        state["player_name"] = message.text[:40]
        state["step"] = "ff_uid"
        await message.answer("এবার তোমার Free Fire UID পাঠাও:")
    elif step == "ff_uid":
        state["ff_uid"] = message.text[:30]
        state["step"] = "team_name"
        await message.answer("Team Name পাঠাও। Solo হলে নিজের Player Name-ই লিখতে পারো:")
    elif step == "team_name":
        state["team_name"] = message.text[:40]
        state["step"] = "roster"
        await message.answer("Team Roster পাঠাও (সদস্যদের নাম/UID)। Solo হলে লিখো: Solo")
    elif step == "roster":
        state["roster"] = message.text[:500]
        async with aiosqlite.connect(DB_PATH) as db:
            try:
                await db.execute(
                    "INSERT INTO registrations(tournament_id,user_id,player_name,ff_uid,team_name,roster,created_at) VALUES(?,?,?,?,?,?,?)",
                    (state["tid"], message.from_user.id, state["player_name"], state["ff_uid"],
                     state["team_name"], message.text[:500], datetime.utcnow().isoformat())
                )
                await db.commit()
                await message.answer("✅ Registration request saved! Tournament admin প্রয়োজন হলে details যাচাই করবেন।", reply_markup=main_menu())
            except aiosqlite.IntegrityError:
                await message.answer("তুমি ইতিমধ্যে এই Tournament-এ register করেছ।", reply_markup=main_menu())
        user_steps.pop(message.from_user.id, None)

@dp.callback_query(F.data == "schedule")
async def schedule(call: CallbackQuery):
    rows = await get_open_tournaments()
    text = "\n\n".join([f"🏆 {t['title']} — {t['mode']}\n📅 {t['match_time']}" for t in rows]) or "কোনো Schedule নেই।"
    await call.message.edit_text("📅 <b>MATCH SCHEDULE</b>\n\n" + text, reply_markup=back_menu())
    await call.answer()

@dp.callback_query(F.data == "rooms")
async def rooms(call: CallbackQuery):
    rows = await get_open_tournaments()
    available = [t for t in rows if t["room_id"]]
    text = "\n\n".join([f"🏆 <b>{t['title']}</b>\nRoom ID: <code>{t['room_id']}</code>\nPassword: <code>{t['room_password']}</code>" for t in available])
    if not text:
        text = "Room details এখনো Admin প্রকাশ করেননি।"
    await call.message.edit_text("🔑 <b>ROOM DETAILS</b>\n\n" + text, reply_markup=back_menu())
    await call.answer()

@dp.callback_query(F.data == "winners")
async def winners(call: CallbackQuery):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT w.result_text,t.title FROM winners w JOIN tournaments t ON t.id=w.tournament_id ORDER BY w.id DESC LIMIT 20")
        rows = await cur.fetchall()
    text = "\n\n".join([f"🏆 <b>{r['title']}</b>\n{r['result_text']}" for r in rows]) or "এখনো কোনো Result প্রকাশিত হয়নি।"
    await call.message.edit_text("📊 <b>WINNERS</b>\n\n" + text, reply_markup=back_menu())
    await call.answer()

@dp.callback_query(F.data == "rules")
async def rules(call: CallbackQuery):
    await call.message.edit_text(
        "📜 <b>TOURNAMENT RULES</b>\n"
        "1. সঠিক Player Name ও UID দাও।\n"
        "2. এক Tournament-এ একবারই Register করা যাবে।\n"
        "3. Room ID/Password Admin প্রকাশ করলে তবেই প্রবেশ করো।\n"
        "4. Fair play বজায় রাখো; cheat বা exploit ব্যবহার নিষিদ্ধ।\n"
        "5. Match-এর আগে Schedule ও Notice দেখে নাও।\n"
        "6. সিদ্ধান্ত/বিতর্কের জন্য Admin Support-এ যোগাযোগ করো।\n"
        "7. এই বটের Tournament-গুলো Free-entry।",
        reply_markup=back_menu()
    )
    await call.answer()

@dp.callback_query(F.data == "support")
async def support(call: CallbackQuery):
    await call.message.edit_text("🆘 Support-এর জন্য Tournament Admin-কে Telegram-এ যোগাযোগ করো। Admin username সেট করতে BOT_SUPPORT_USERNAME environment variable ব্যবহার করতে পারো।", reply_markup=back_menu())
    await call.answer()

@dp.message(Command("admin"))
async def admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Admin only.")
        return
    await message.answer(
        "<b>ADMIN PANEL</b>\n"
        "/newtournament title|solo/duo/squad|date & time|prize info|slots\n"
        "/setroom tournament_id|room_id|password\n"
        "/close tournament_id\n"
        "/announce message\n"
        "/result tournament_id|result text\n"
        "/registrations tournament_id"
    )

@dp.message(Command("newtournament"))
async def new_tournament(message: Message):
    if not is_admin(message.from_user.id):
        return
    raw = message.text.partition(" ")[2]
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) != 5:
        await message.answer("Format:\n/newtournament title|solo/duo/squad|date & time|prize info|slots")
        return
    title, mode, match_time, prize, slots = parts
    mode = mode.lower()
    if mode not in MODES or not slots.isdigit() or int(slots) < 2:
        await message.answer("Mode solo/duo/squad হতে হবে এবং slots কমপক্ষে 2 দিন।")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("INSERT INTO tournaments(title,mode,match_time,prize,slots) VALUES(?,?,?,?,?)",
                               (title[:80], MODES[mode], match_time[:80], prize[:120], int(slots)))
        await db.commit()
        tid = cur.lastrowid
    await message.answer(f"✅ Tournament created! ID: <code>{tid}</code>")

@dp.message(Command("setroom"))
async def set_room(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = [p.strip() for p in message.text.partition(" ")[2].split("|")]
    if len(parts) != 3 or not parts[0].isdigit():
        await message.answer("Format: /setroom tournament_id|room_id|password")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE tournaments SET room_id=?,room_password=? WHERE id=?", (parts[1], parts[2], int(parts[0])))
        await db.commit()
    await message.answer("✅ Room details updated.")

@dp.message(Command("close"))
async def close_tournament(message: Message):
    if not is_admin(message.from_user.id):
        return
    tid = message.text.partition(" ")[2].strip()
    if not tid.isdigit():
        await message.answer("Format: /close tournament_id")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE tournaments SET status='closed' WHERE id=?", (int(tid),))
        await db.commit()
    await message.answer("✅ Tournament closed.")

@dp.message(Command("announce"))
async def announce(message: Message, bot: Bot):
    if not is_admin(message.from_user.id):
        return
    body = message.text.partition(" ")[2].strip()
    if not body:
        await message.answer("Format: /announce message")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT DISTINCT user_id FROM registrations")
        users = [r[0] for r in await cur.fetchall()]
    sent = 0
    for uid in users:
        try:
            await bot.send_message(uid, "📢 <b>TOURNAMENT NOTICE</b>\n\n" + body)
            sent += 1
        except Exception:
            pass
    await message.answer(f"Notice sent to {sent} registered players.")

@dp.message(Command("result"))
async def add_result(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = [p.strip() for p in message.text.partition(" ")[2].split("|", 1)]
    if len(parts) != 2 or not parts[0].isdigit():
        await message.answer("Format: /result tournament_id|result text")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO winners(tournament_id,result_text) VALUES(?,?)", (int(parts[0]), parts[1][:1000]))
        await db.commit()
    await message.answer("🏆 Result published.")

@dp.message(Command("registrations"))
async def registrations(message: Message):
    if not is_admin(message.from_user.id):
        return
    tid = message.text.partition(" ")[2].strip()
    if not tid.isdigit():
        await message.answer("Format: /registrations tournament_id")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT player_name,ff_uid,team_name,roster,user_id FROM registrations WHERE tournament_id=?", (int(tid),))
        rows = await cur.fetchall()
    if not rows:
        await message.answer("No registrations yet.")
        return
    for r in rows:
        await message.answer(
            f"👤 {r['player_name']} | UID: {r['ff_uid']}\n"
            f"Team: {r['team_name']}\nRoster: {r['roster']}\nTelegram ID: <code>{r['user_id']}</code>"
        )

async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is missing.")
    await init_db()
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
