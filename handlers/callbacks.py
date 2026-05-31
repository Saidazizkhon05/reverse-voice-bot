"""
handlers/callbacks.py
---------------------
Handles inline keyboard button presses.

Currently handles:
    judge:correct:<game_id>  — Sender says guesser was correct
    judge:wrong:<game_id>    — Sender says guesser was wrong
"""

import logging

from telegram import Update
from telegram.ext import ContextTypes
from telegram.error import Forbidden

from game import game_manager, GameState

logger = logging.getLogger(__name__)


async def judgment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Called when the Sender taps ✅ Correct or ❌ Wrong.

    callback_data format: "judge:<verdict>:<game_id>"
    """
    query  = update.callback_query
    user   = update.effective_user

    await query.answer()  # Remove the loading spinner on the button

    # Parse callback data
    parts = query.data.split(":")
    if len(parts) != 3 or parts[0] != "judge":
        return

    _, verdict, game_id = parts

    # Load session by game_id (not by user_id, to be safe)
    session = game_manager.get_session(user.id)
    if session is None or session.game_id != game_id:
        await query.edit_message_caption(
            caption="⚠️ This game has already ended or the button is outdated."
        )
        return

    # Only the current sender can judge
    if user.id != session.sender_id:
        await query.answer("⚠️ Only the challenger can judge this round!", show_alert=True)
        return

    if session.state != GameState.WAITING_FOR_JUDGMENT:
        await query.answer("⚠️ Judgment already submitted for this round.", show_alert=True)
        return

    # ── Resolve names ────────────────────────────────────────────────────
    try:
        p1_chat = await context.bot.get_chat(session.player1_id)
        p2_chat = await context.bot.get_chat(session.player2_id)
        name1   = p1_chat.first_name
        name2   = p2_chat.first_name
    except Exception:
        name1, name2 = "Player 1", "Player 2"

    sender_name  = name1 if session.sender_id  == session.player1_id else name2
    guesser_name = name1 if session.guesser_id == session.player1_id else name2

    # ── Award point ──────────────────────────────────────────────────────
    if verdict == "correct":
        session.award_point(session.guesser_id)
        result_emoji  = "✅"
        result_text   = f"*{guesser_name}* guessed correctly! *+1 point* for {guesser_name}."
    else:
        session.award_point(session.sender_id)
        result_emoji  = "❌"
        result_text   = f"*{guesser_name}* didn't get it. *+1 point* for {sender_name} (trickier challenge!)."

    score_line = session.score_line(name1, name2)

    # ── Swap roles and prepare next round ────────────────────────────────
    session.swap_roles()  # increments round, resets state to WAITING_FOR_VOICE

    new_sender_id  = session.sender_id
    new_sender_name = name1 if new_sender_id == session.player1_id else name2

    round_summary = (
        f"{result_emoji} *Round result:* {result_text}\n\n"
        f"📊 {score_line}\n\n"
        f"🔄 Roles swapped! *{new_sender_name}* is now the Sender.\n"
        f"🎙️ {new_sender_name}, send me your voice message for *Round {session.round}*!"
    )

    # Edit the judgment message so the button disappears
    await query.edit_message_caption(
        caption=f"{result_emoji} Judgment submitted — {result_text}",
        parse_mode="Markdown",
    )

    # Notify both players
    for player_id in (session.player1_id, session.player2_id):
        try:
            await context.bot.send_message(
                chat_id=player_id,
                text=round_summary,
                parse_mode="Markdown",
            )
        except Forbidden:
            pass

    logger.info(
        "Game %s round %s judgment: verdict=%s, new_sender=%s",
        session.game_id, session.round - 1, verdict, new_sender_id,
    )
