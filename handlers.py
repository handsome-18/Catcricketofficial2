import os
import random
import re
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType
from telegram.ext import ContextTypes
from .db import connect

CREATOR_ID = int(os.getenv("CREATOR_ID", "0") or 0)

def active_match(chat_id):
    with connect() as c:
        return c.execute("SELECT * FROM matches WHERE chat_id=? AND status!='finished' ORDER BY id DESC LIMIT 1", (chat_id,)).fetchone()

def is_host(match, user_id):
    return match and match["host_id"] == user_id

def match_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👑 I'M THE HOST", callback_data="claim_host")],
        [InlineKeyboardButton("SOLO", callback_data="mode:SOLO"),
         InlineKeyboardButton("1v1", callback_data="mode:1v1"),
         InlineKeyboardButton("TEAM", callback_data="mode:TEAM")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🏏 Welcome to Cricket Tournament Arena V5!\n"
        "Add me to your group, then use /newgame.\n"
        "Players must open my private chat and press Start before DM scoring."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🏏 V5 Commands\n"
        "/newgame - create a match\n/a - add player to Team A (reply to their message)\n"
        "/b - add player to Team B (reply to their message)\n"
        "/players - show both squads\n/toss - run toss\n/startgame - start match\n"
        "/score - show score\n/pause and /resume - host controls\n"
        "/endgame - request secure end confirmation\n"
        "Creator: /setendcode 1234"
    )

async def newgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == ChatType.PRIVATE:
        await update.message.reply_text("Please use /newgame inside your Telegram group.")
        return
    old = active_match(update.effective_chat.id)
    if old:
        await update.message.reply_text(f"⚠️ Active match #{old['id']} already exists. Finish it before creating another.")
        return
    with connect() as c:
        cur = c.execute("INSERT INTO matches(chat_id) VALUES(?)", (update.effective_chat.id,))
        mid = cur.lastrowid
    await update.message.reply_text(
        f"🏏 CRICKET TOURNAMENT ARENA V5\nMatch ID: #{mid}\n"
        "Choose a Host first. The first person to press the Host button becomes Host.",
        reply_markup=match_keyboard()
    )

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    chat_id = q.message.chat_id
    user = q.from_user
    match = active_match(chat_id)
    if not match:
        await q.edit_message_text("No active match. Use /newgame.")
        return
    data = q.data
    if data.startswith("toss:"):
        if not is_host(match, user.id):
            await q.answer("Only Host can run the toss.", show_alert=True)
            return
        method = data.split(":", 1)[1]
        if method == "dice":
            a, b = random.randint(1, 6), random.randint(1, 6)
            winner = "Team A" if a > b else "Team B" if b > a else "Tie"
            result = f"🎲 Dice: Team A {a} — Team B {b}. Winner: {winner}"
        else:
            result = f"🪙 Toss choice selected: {method.upper()}. Captains' choice flow will be added in the next phase."
        with connect() as c:
            c.execute("UPDATE matches SET toss_text=? WHERE id=?", (result, match["id"]))
        await q.edit_message_text(result)
        return
    if data.startswith("endconfirm:"):
        if not is_host(match, user.id):
            await q.answer("Only Host can confirm.", show_alert=True)
            return
        mid = int(data.split(":", 1)[1])
        with connect() as c:
            c.execute("UPDATE matches SET status='finished' WHERE id=? AND chat_id=?", (mid, chat_id))
        await q.edit_message_text(f"🏁 MATCH #{mid} FINISHED.")
        return
    if data.startswith("endcancel:"):
        await q.edit_message_text("❎ Match ending cancelled. Match remains active.")
        return
    if data == "claim_host":
        if match["host_id"]:
            await q.answer("Host already selected.", show_alert=True)
            return
        with connect() as c:
            c.execute("UPDATE matches SET host_id=?,host_name=? WHERE id=? AND host_id IS NULL",
                      (user.id, user.full_name, match["id"]))
        await q.edit_message_text(
            f"👑 HOST SELECTED: {user.full_name}\nMatch ID: #{match['id']}\n"
            "Choose mode:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("SOLO", callback_data="mode:SOLO"),
                InlineKeyboardButton("1v1", callback_data="mode:1v1"),
                InlineKeyboardButton("TEAM", callback_data="mode:TEAM")
            ]])
        )
        return
    if data.startswith("mode:"):
        if not is_host(match, user.id):
            await q.answer("Only Host can select the mode.", show_alert=True)
            return
        mode = data.split(":",1)[1]
        with connect() as c:
            c.execute("UPDATE matches SET mode=? WHERE id=?", (mode, match["id"]))
        await q.edit_message_text(
            f"✅ Mode: {mode}\nHost: {match['host_name']}\n"
            "Set teams and overs using /setup (setup wizard is being added in the next phase).\n"
            "Add players with /a and /b, then /players."
        )
        return

async def _add_player(update, side):
    msg = update.effective_message
    match = active_match(update.effective_chat.id)
    if not match:
        await msg.reply_text("Create a match first with /newgame.")
        return
    if not is_host(match, update.effective_user.id):
        await msg.reply_text("Only the Host can add players in this build.")
        return
    target = msg.reply_to_message.from_user if msg.reply_to_message else None
    if target:
        tid, name = target.id, target.full_name
    elif context_args := (msg.text or "").split(maxsplit=1)[1:]:
        raw = context_args[0].strip()
        if not raw.isdigit():
            await msg.reply_text("Use by replying to a player's message, or provide a numeric Telegram ID.")
            return
        tid = int(raw)
        try:
            chat = await update.get_bot().get_chat(tid)
            name = chat.full_name or chat.first_name or str(tid)
        except Exception:
            name = f"Player {tid}"
    else:
        await msg.reply_text("Reply to the player's message with /a or /b, or use /a 123456789.")
        return
    try:
        with connect() as c:
            c.execute("INSERT INTO players(match_id,side,telegram_id,display_name) VALUES(?,?,?,?)",
                      (match["id"], side, tid, name))
        await msg.reply_text(f"✅ {name} added to Team {side}.")
    except Exception:
        await msg.reply_text("⚠️ Player already added to this match.")

async def add_a(update, context):
    await _add_player(update, "A")

async def add_b(update, context):
    await _add_player(update, "B")

async def remove_player(update: Update, context: ContextTypes.DEFAULT_TYPE):
    match = active_match(update.effective_chat.id)
    if not match or not is_host(match, update.effective_user.id):
        await update.message.reply_text("Only the active match Host can remove players.")
        return
    if not context.args or not re.fullmatch(r"[AB][1-9][0-9]*", context.args[0].upper()):
        await update.message.reply_text("Usage: /remove A1 or /remove B2")
        return
    code = context.args[0].upper()
    side = code[0]
    index = int(code[1:]) - 1
    with connect() as c:
        rows = c.execute("SELECT id FROM players WHERE match_id=? AND side=? ORDER BY id", (match["id"], side)).fetchall()
        if index >= len(rows):
            await update.message.reply_text("Player number not found.")
            return
        c.execute("DELETE FROM players WHERE id=?", (rows[index]["id"],))
    await update.message.reply_text(f"✅ Removed {code}.")

async def roster(update: Update, context: ContextTypes.DEFAULT_TYPE):
    match = active_match(update.effective_chat.id)
    if not match:
        await update.message.reply_text("No active match.")
        return
    with connect() as c:
        rows = c.execute("SELECT side,telegram_id,display_name FROM players WHERE match_id=? ORDER BY side,id", (match["id"],)).fetchall()
    a = [r for r in rows if r["side"] == "A"]
    b = [r for r in rows if r["side"] == "B"]
    def fmt(items, side):
        return "\n".join(f"{side}{i+1}. {p['display_name']}" for i,p in enumerate(items)) or "No players added"
    await update.message.reply_text(
        f"🏏 MATCH #{match['id']} | {match['mode'] or 'Mode not selected'}\n\n"
        f"🔴 TEAM A ({len(a)})\n{fmt(a,'A')}\n\n"
        f"🔵 TEAM B ({len(b)})\n{fmt(b,'B')}"
    )

async def toss(update: Update, context: ContextTypes.DEFAULT_TYPE):
    match = active_match(update.effective_chat.id)
    if not match or not is_host(match, update.effective_user.id):
        await update.message.reply_text("Only Host can run the toss.")
        return
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎲 Dice Toss", callback_data="toss:dice")],
        [InlineKeyboardButton("EVEN", callback_data="toss:even"),
         InlineKeyboardButton("ODD", callback_data="toss:odd")]
    ])
    await update.message.reply_text("Choose toss method:", reply_markup=kb)

async def startgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    match = active_match(update.effective_chat.id)
    if not match or not is_host(match, update.effective_user.id):
        await update.message.reply_text("Only Host can start the match.")
        return
    with connect() as c:
        count_a = c.execute("SELECT COUNT(*) n FROM players WHERE match_id=? AND side='A'", (match["id"],)).fetchone()["n"]
        count_b = c.execute("SELECT COUNT(*) n FROM players WHERE match_id=? AND side='B'", (match["id"],)).fetchone()["n"]
        if count_a == 0 or count_b == 0:
            await update.message.reply_text("Add at least one player to both teams before starting.")
            return
        c.execute("UPDATE matches SET status='live',runs=0,wickets=0,balls=0 WHERE id=?", (match["id"],))
    await update.message.reply_text(
        f"🏏 MATCH #{match['id']} STARTED\n"
        f"🔴 {match['team_a']} — {count_a} players\n"
        f"🔵 {match['team_b']} — {count_b} players\n"
        "Use /score to view the current score."
    )

async def score(update: Update, context: ContextTypes.DEFAULT_TYPE):
    match = active_match(update.effective_chat.id)
    if not match:
        await update.message.reply_text("No active match.")
        return
    overs = f"{match['balls']//6}.{match['balls']%6}"
    await update.message.reply_text(
        f"🏏 MATCH #{match['id']}\n"
        f"Score: {match['runs']}/{match['wickets']}\n"
        f"Overs: {overs}\nStatus: {match['status']}"
    )

async def pause(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _set_pause(update, True)

async def resume(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _set_pause(update, False)

async def _set_pause(update, value):
    match = active_match(update.effective_chat.id)
    if not match or not is_host(match, update.effective_user.id):
        await update.message.reply_text("Only Host can control pause/resume.")
        return
    with connect() as c:
        c.execute("UPDATE matches SET paused=? WHERE id=?", (int(value), match["id"]))
    await update.message.reply_text("⏸ Match paused." if value else "▶️ Match resumed.")

async def set_endcode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != CREATOR_ID:
        await update.message.reply_text("Creator only.")
        return
    if len(context.args) != 1 or not re.fullmatch(r"\d{4}", context.args[0]):
        await update.message.reply_text("Usage: /setendcode 1234 (exactly 4 digits)")
        return
    with connect() as c:
        c.execute("INSERT INTO settings(key,value) VALUES('end_code',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (context.args[0],))
    await update.message.reply_text("✅ End-game activation code saved.")

async def endgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    match = active_match(update.effective_chat.id)
    if not match or not is_host(match, update.effective_user.id):
        await update.message.reply_text("Only Host can request match ending.")
        return
    if not context.args:
        await update.message.reply_text("Usage: /endgame 4DIGITCODE")
        return
    with connect() as c:
        row = c.execute("SELECT value FROM settings WHERE key='end_code'").fetchone()
        if not row or context.args[0] != row["value"]:
            await update.message.reply_text("❌ Wrong activation code. Match remains active.")
            return
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ CORRECT – CONFIRM", callback_data=f"endconfirm:{match['id']}"),
        InlineKeyboardButton("❌ CANCEL", callback_data=f"endcancel:{match['id']}")
    ]])
    await update.message.reply_text("Code accepted. Confirm ending this match:", reply_markup=kb)

async def dm_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = (update.message.text or "").strip()
    if raw not in {"0","1","2","3","4","5","6"}:
        await update.message.reply_text("For scoring, enter one number from 0 to 6.")
        return
    await update.message.reply_text("No active scoring assignment for you. Host must assign you as striker or bowler.")
