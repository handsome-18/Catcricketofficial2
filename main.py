import logging
import os
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from arena.handlers import (
    start, newgame, callback_router, add_a, add_b, remove_player,
    roster, toss, startgame, score, pause, resume, endgame, set_endcode,
    dm_number, help_command
)
from arena.db import init_db

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO
)
log = logging.getLogger(__name__)

def main():
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is missing. Add it to your hosting environment variables.")
    init_db()
    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("newgame", newgame))
    app.add_handler(CommandHandler("a", add_a))
    app.add_handler(CommandHandler("b", add_b))
    app.add_handler(CommandHandler("remove", remove_player))
    app.add_handler(CommandHandler("players", roster))
    app.add_handler(CommandHandler("toss", toss))
    app.add_handler(CommandHandler("startgame", startgame))
    app.add_handler(CommandHandler("score", score))
    app.add_handler(CommandHandler("pause", pause))
    app.add_handler(CommandHandler("resume", resume))
    app.add_handler(CommandHandler("endgame", endgame))
    app.add_handler(CommandHandler("setendcode", set_endcode))
    app.add_handler(CallbackQueryHandler(callback_router))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, dm_number))

    log.info("Cricket Tournament Arena V5 starting...")
    app.run_polling(allowed_updates=["message", "callback_query"])

if __name__ == "__main__":
    main()
