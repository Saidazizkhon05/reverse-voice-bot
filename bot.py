"""
Reverse Voice Bot
-----------------
A Telegram bot that receives a voice message and replies with
the same audio reversed from end to beginning.

How it works:
  1. User sends a voice message (or audio file).
  2. Bot downloads it.
  3. pydub reverses the audio in memory.
  4. Bot sends the reversed file back as a voice message.
"""

import logging
import os
from io import BytesIO

from pydub import AudioSegment
from telegram import Update, Voice
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from config import BOT_TOKEN

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

async def reverse_audio(file_bytes: bytes, fmt: str = "ogg") -> BytesIO:
    """
    Load *file_bytes* as an AudioSegment, reverse it, and return a BytesIO
    buffer ready for uploading.

    Args:
        file_bytes: Raw audio data downloaded from Telegram.
        fmt:        Format hint for pydub (usually 'ogg' for voice messages).

    Returns:
        A seeked BytesIO buffer containing the reversed audio in OGG format.
    """
    # Load into pydub
    audio: AudioSegment = AudioSegment.from_file(BytesIO(file_bytes), format=fmt)

    # Reverse — pydub makes this a one-liner
    reversed_audio: AudioSegment = audio.reverse()

    # Export to an in-memory buffer (OGG works well as a Telegram voice note)
    output = BytesIO()
    reversed_audio.export(output, format="ogg", codec="libopus")
    output.seek(0)
    return output


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Greet the user and explain what the bot does."""
    await update.message.reply_text(
        "👋 Hello! I'm the *Reverse Voice Bot*.\n\n"
        "Send me any voice message and I'll send it back to you — played *in reverse*! 🔄\n\n"
        "Commands:\n"
        "  /start — show this message\n"
        "  /help  — show usage tips",
        parse_mode="Markdown",
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show usage tips."""
    await update.message.reply_text(
        "🎙️ *How to use:*\n\n"
        "1. Press the microphone icon in Telegram and record a voice message.\n"
        "2. Send it to me.\n"
        "3. I'll reply with the reversed version in a few seconds.\n\n"
        "You can also send a regular audio file — I'll reverse that too! 🎵",
        parse_mode="Markdown",
    )


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle incoming voice messages.

    Steps:
        1. Download the voice file from Telegram servers.
        2. Reverse the audio using pydub.
        3. Reply with the reversed audio as a voice note.
    """
    message = update.message
    voice: Voice = message.voice

    logger.info(
        "Received voice message from user=%s (file_id=%s, duration=%ds)",
        message.from_user.id,
        voice.file_id,
        voice.duration,
    )

    # Let the user know we're working on it
    await message.reply_text("⏳ Reversing your voice… please wait!")

    # Download
    file = await context.bot.get_file(voice.file_id)
    file_bytes = await file.download_as_bytearray()

    # Reverse
    reversed_buffer = await reverse_audio(bytes(file_bytes), fmt="ogg")

    # Reply
    await message.reply_voice(
        voice=reversed_buffer,
        caption="🔄 Here's your reversed voice message!",
    )
    logger.info("Replied with reversed voice to user=%s", message.from_user.id)


async def handle_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle incoming audio files (e.g. MP3, WAV, FLAC uploaded as documents).

    Works the same way as handle_voice but tries to detect the file format
    from the MIME type so pydub can decode it correctly.
    """
    message = update.message
    audio = message.audio or message.document  # covers both audio and file uploads

    logger.info(
        "Received audio file from user=%s (file_id=%s)",
        message.from_user.id,
        audio.file_id,
    )

    await message.reply_text("⏳ Reversing your audio… please wait!")

    # Detect format from MIME type, fallback to 'mp3'
    mime = getattr(audio, "mime_type", None) or "audio/mpeg"
    fmt = mime.split("/")[-1]  # e.g. "ogg", "mpeg" → "mp3" below
    if fmt == "mpeg":
        fmt = "mp3"

    # Download
    file = await context.bot.get_file(audio.file_id)
    file_bytes = await file.download_as_bytearray()

    # Reverse
    reversed_buffer = await reverse_audio(bytes(file_bytes), fmt=fmt)

    # Reply as a voice note
    await message.reply_voice(
        voice=reversed_buffer,
        caption="🔄 Here's your reversed audio!",
    )
    logger.info("Replied with reversed audio to user=%s", message.from_user.id)


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Catch-all for unsupported message types."""
    await update.message.reply_text(
        "🤷 I only understand voice messages and audio files.\n"
        "Send me one and I'll reverse it for you!"
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    """Build and start the bot using long polling."""
    app = Application.builder().token(BOT_TOKEN).build()

    # Register handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))
    app.add_handler(MessageHandler(filters.AUDIO, handle_audio))
    app.add_handler(
        MessageHandler(
            filters.Document.AUDIO,  # audio sent as a file/document
            handle_audio,
        )
    )
    # Fallback for anything else
    app.add_handler(MessageHandler(filters.ALL, unknown))

    logger.info("Bot is running. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
