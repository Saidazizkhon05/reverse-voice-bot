"""
bot.py
------
Entry point. Builds the Telegram Application and registers all handlers.

Structure:
    bot.py                  ← you are here (wiring only, no logic)
    game.py                 ← game state (GameSession, GameManager)
    handlers/
        commands.py         ← /start /help /game /accept /decline /score /endgame
        voice.py            ← voice message routing (solo + game steps)
        callbacks.py        ← inline button callbacks (judgment ✅/❌)
"""

import logging

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import BOT_TOKEN
from handlers.commands import (
    start,
    help_command,
    game_command,
    accept_command,
    decline_command,
    score_command,
    endgame_command,
)
from handlers.voice import handle_voice, handle_audio
from handlers.callbacks import judgment_callback

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Fallback
# ---------------------------------------------------------------------------

async def unknown(update: Update, _) -> None:
    """Catch-all for unsupported message types."""
    await update.message.reply_text(
        "🤷 I only understand voice messages and audio files (or game commands).\n"
        "Send /help for usage info."
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()

    # ── Commands ────────────────────────────────────────────────────────
    app.add_handler(CommandHandler("start",   start))
    app.add_handler(CommandHandler("help",    help_command))
    app.add_handler(CommandHandler("game",    game_command))
    app.add_handler(CommandHandler("accept",  accept_command))
    app.add_handler(CommandHandler("decline", decline_command))
    app.add_handler(CommandHandler("score",   score_command))
    app.add_handler(CommandHandler("endgame", endgame_command))

    # ── Voice & Audio ────────────────────────────────────────────────────
    app.add_handler(MessageHandler(filters.VOICE,         handle_voice))
    app.add_handler(MessageHandler(filters.AUDIO,         handle_audio))
    app.add_handler(MessageHandler(filters.Document.AUDIO, handle_audio))

    # ── Inline keyboard callbacks ─────────────────────────────────────────
    app.add_handler(CallbackQueryHandler(judgment_callback, pattern=r"^judge:"))

    # ── Fallback ─────────────────────────────────────────────────────────
    app.add_handler(MessageHandler(filters.ALL, unknown))

    logger.info("Bot is running. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
