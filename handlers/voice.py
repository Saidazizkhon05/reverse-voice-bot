"""
handlers/voice.py
-----------------
Handles all incoming voice messages.

If the sender is NOT in a game → solo mode (just reverse and reply).
If the sender IS in a game → route to the correct game step.

Game steps:
    Step 1 — Sender sends voice
        • Reverse it → send to Guesser's DM
        • Advance state to WAITING_FOR_GUESS

    Step 2 — Guesser sends voice
        • Reverse it → send back to Guesser ("hear your own attempt reversed")
        • Also send Guesser's reversed attempt to Sender with judgment buttons
        • Advance state to WAITING_FOR_JUDGMENT
"""

import logging
from io import BytesIO

from pydub import AudioSegment
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes
from telegram.error import Forbidden

from game import game_manager, GameState

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Audio helper (same as original bot.py, kept here for locality)
# ---------------------------------------------------------------------------

async def reverse_audio(file_bytes: bytes, fmt: str = "ogg") -> BytesIO:
    """Reverse raw audio bytes and return an OGG BytesIO buffer."""
    audio: AudioSegment = AudioSegment.from_file(BytesIO(file_bytes), format=fmt)
    reversed_audio: AudioSegment = audio.reverse()
    output = BytesIO()
    reversed_audio.export(output, format="ogg", codec="libopus")
    output.seek(0)
    return output


# ---------------------------------------------------------------------------
# Main voice handler
# ---------------------------------------------------------------------------

async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Entry point for all voice messages."""
    user    = update.effective_user
    message = update.message
    voice   = message.voice

    # Register username → user_id mapping so /game can find this user later
    if user.username:
        umap = context.bot_data.setdefault("username_map", {})
        umap[user.username.lower()] = user.id

    session = game_manager.get_session(user.id)

    if session is None:
        # ── Solo mode ────────────────────────────────────────────────────
        await _solo_reverse(update, context, voice)
        return

    # ── Game mode ────────────────────────────────────────────────────────
    if session.state == GameState.WAITING_FOR_VOICE and user.id == session.sender_id:
        await _game_step1_sender(update, context, voice, session)

    elif session.state == GameState.WAITING_FOR_GUESS and user.id == session.guesser_id:
        await _game_step2_guesser(update, context, voice, session)

    elif session.state == GameState.WAITING_FOR_JUDGMENT:
        await message.reply_text(
            "⏳ Waiting for the judgment (✅/❌) before the next round."
        )

    else:
        # It's not your turn
        await message.reply_text("⏳ It's not your turn yet! Please wait.")


# ---------------------------------------------------------------------------
# Solo mode
# ---------------------------------------------------------------------------

async def _solo_reverse(update, context, voice) -> None:
    """No active game — just reverse and reply like the original bot."""
    message = update.message
    logger.info("Solo reverse for user=%s", update.effective_user.id)

    await message.reply_text("⏳ Reversing your voice… please wait!")

    file      = await context.bot.get_file(voice.file_id)
    raw_bytes = bytes(await file.download_as_bytearray())
    reversed_buf = await reverse_audio(raw_bytes)

    await message.reply_voice(
        voice=reversed_buf,
        caption="🔄 Here's your reversed voice!",
    )


# ---------------------------------------------------------------------------
# Game Step 1 — Sender speaks
# ---------------------------------------------------------------------------

async def _game_step1_sender(update, context, voice, session) -> None:
    """
    Player sends a voice → reverse it → deliver to Guesser's DM.
    """
    message = update.message
    sender  = update.effective_user

    await message.reply_text("⏳ Got it! Sending the challenge to your opponent…")

    # Download + reverse
    file      = await context.bot.get_file(voice.file_id)
    raw_bytes = bytes(await file.download_as_bytearray())
    reversed_buf = await reverse_audio(raw_bytes)

    # Send reversed audio to guesser
    try:
        sent = await context.bot.send_voice(
            chat_id=session.guesser_id,
            voice=reversed_buf,
            caption=(
                f"🎮 *Round {session.round}* — Challenge from *{sender.first_name}*!\n\n"
                "🎧 Listen carefully and try to figure out what they said.\n"
                "🎙️ Record yourself saying it and send it to me!"
            ),
            parse_mode="Markdown",
        )
        # Store the file_id so we can reference it later
        session.challenge_file_id = sent.voice.file_id
    except Forbidden:
        await message.reply_text(
            "❌ I couldn't DM your opponent. They may have blocked me."
        )
        return

    # Advance state
    session.state = GameState.WAITING_FOR_GUESS
    await message.reply_text(
        "✅ Challenge sent! Waiting for your opponent's guess…"
    )

    logger.info(
        "Game %s round %s: sender=%s sent challenge",
        session.game_id, session.round, sender.id,
    )


# ---------------------------------------------------------------------------
# Game Step 2 — Guesser responds
# ---------------------------------------------------------------------------

async def _game_step2_guesser(update, context, voice, session) -> None:
    """
    Guesser sends voice → reverse it → send back to Guesser + send to Sender
    with ✅/❌ judgment buttons.
    """
    message = update.message
    guesser = update.effective_user

    await message.reply_text("⏳ Reversing your answer…")

    # Download + reverse guesser's voice
    file      = await context.bot.get_file(voice.file_id)
    raw_bytes = bytes(await file.download_as_bytearray())

    # We need TWO separate buffers (BytesIO can only be read once)
    reversed_buf1 = await reverse_audio(raw_bytes)
    reversed_buf2 = await reverse_audio(raw_bytes)

    # Send reversed version back to guesser so they can hear their answer
    await message.reply_voice(
        voice=reversed_buf1,
        caption=(
            "🔄 *This is what your answer sounds like reversed.*\n"
            "Does it match what Player 1 originally said?"
        ),
        parse_mode="Markdown",
    )

    # Build judgment keyboard for the sender
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Correct!",
                callback_data=f"judge:correct:{session.game_id}",
            ),
            InlineKeyboardButton(
                "❌ Wrong",
                callback_data=f"judge:wrong:{session.game_id}",
            ),
        ]
    ])

    # Send guesser's reversed attempt to sender for judgment
    try:
        await context.bot.send_voice(
            chat_id=session.sender_id,
            voice=reversed_buf2,
            caption=(
                f"🎮 *Round {session.round}* — {guesser.first_name}'s answer reversed:\n\n"
                "Did they guess what you originally said?"
            ),
            parse_mode="Markdown",
            reply_markup=keyboard,
        )
    except Forbidden:
        await message.reply_text(
            "❌ I couldn't reach the other player to ask for judgment."
        )
        return

    # Advance state
    session.state = GameState.WAITING_FOR_JUDGMENT

    logger.info(
        "Game %s round %s: guesser=%s submitted answer",
        session.game_id, session.round, guesser.id,
    )


# ---------------------------------------------------------------------------
# Audio file handler (same routing as voice)
# ---------------------------------------------------------------------------

async def handle_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle uploaded audio files — treated the same as voice in solo mode."""
    user    = update.effective_user
    message = update.message
    audio   = message.audio or message.document

    if user.username:
        umap = context.bot_data.setdefault("username_map", {})
        umap[user.username.lower()] = user.id

    # Audio files only work in solo mode for now
    if game_manager.is_in_game(user.id):
        await message.reply_text(
            "🎮 You're in a game — please send a *voice message*, not an audio file.",
            parse_mode="Markdown",
        )
        return

    await message.reply_text("⏳ Reversing your audio… please wait!")

    mime  = getattr(audio, "mime_type", None) or "audio/mpeg"
    fmt   = mime.split("/")[-1]
    if fmt == "mpeg":
        fmt = "mp3"

    file      = await context.bot.get_file(audio.file_id)
    raw_bytes = bytes(await file.download_as_bytearray())
    reversed_buf = await reverse_audio(raw_bytes)

    await message.reply_voice(
        voice=reversed_buf,
        caption="🔄 Here's your reversed audio!",
    )
