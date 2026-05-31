"""
handlers/commands.py
--------------------
All slash-command handlers:
    /start   — greeting
    /help    — usage tips
    /game    — invite another player
    /accept  — accept a pending game invite
    /decline — decline a pending game invite
    /score   — show current scores
    /endgame — end the current game
"""

import logging

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes
from telegram.error import Forbidden

from game import game_manager, GameState

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# /start
# ---------------------------------------------------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 Hello! I'm the *Reverse Voice Bot*.\n\n"
        "🎙️ *Solo mode:* Send me a voice message and I'll reverse it.\n\n"
        "🎮 *Game mode:* Challenge a friend!\n"
        "  `/game @their_username` — invite them\n"
        "  `/accept` — accept an invite\n"
        "  `/score` — see scores\n"
        "  `/endgame` — end the game\n\n"
        "Use /help for full details.",
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# /help
# ---------------------------------------------------------------------------

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🎮 *Game rules:*\n\n"
        "1. Player 1 sends a voice message to me.\n"
        "2. I reverse it and send it to Player 2's DM.\n"
        "3. Player 2 tries to say what Player 1 originally said, and sends me that voice.\n"
        "4. I reverse Player 2's voice so they can hear if their answer sounds right.\n"
        "5. Player 1 judges: ✅ Correct or ❌ Wrong.\n"
        "6. Correct → +1 for Player 2. Wrong → +1 for Player 1. Roles then swap!\n\n"
        "⚠️ *Both players must send /start to the bot before playing.*",
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# /game @username
# ---------------------------------------------------------------------------

async def game_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    inviter = update.effective_user

    # Must be used in a private DM chat
    if update.effective_chat.type != "private":
        await update.message.reply_text(
            "⚠️ Please use /game in a private chat with me, not in a group."
        )
        return

    # Check inviter isn't already in a game
    if game_manager.is_in_game(inviter.id):
        await update.message.reply_text(
            "⚠️ You're already in a game! Use /endgame to end it first."
        )
        return

    # Expect exactly one @mention
    if not context.args or not context.args[0].startswith("@"):
        await update.message.reply_text(
            "Usage: `/game @username`\nExample: `/game @john_doe`",
            parse_mode="Markdown",
        )
        return

    invitee_username = context.args[0].lstrip("@").lower()

    # We can't look up a user_id by username without them having interacted
    # with the bot. Store the username in the invite and resolve when they /accept.
    if not hasattr(context.bot_data, "__game_username_map__"):
        context.bot_data["username_map"] = context.bot_data.get("username_map", {})

    username_map: dict = context.bot_data.get("username_map", {})

    # Find invitee_id from the username map (populated on /start)
    invitee_id = username_map.get(invitee_username)

    if not invitee_id:
        await update.message.reply_text(
            f"❌ I don't know @{invitee_username} yet.\n"
            "Ask them to send /start to me first so I can find them!"
        )
        return

    if game_manager.is_in_game(invitee_id):
        await update.message.reply_text(
            f"⚠️ @{invitee_username} is already in another game."
        )
        return

    # Register the pending invite
    game_manager.add_invite(inviter_id=inviter.id, invitee_id=invitee_id)

    # DM the invitee
    try:
        await context.bot.send_message(
            chat_id=invitee_id,
            text=(
                f"🎮 *{inviter.first_name}* (@{inviter.username}) wants to play "
                f"the *Reverse Voice Game* with you!\n\n"
                "Reply with /accept to join or /decline to refuse."
            ),
            parse_mode="Markdown",
        )
    except Forbidden:
        game_manager.remove_invite(invitee_id)
        await update.message.reply_text(
            f"❌ I couldn't DM @{invitee_username}. They need to send /start to me first."
        )
        return

    await update.message.reply_text(
        f"✅ Invite sent to @{invitee_username}! Waiting for them to /accept…"
    )


# ---------------------------------------------------------------------------
# /accept
# ---------------------------------------------------------------------------

async def accept_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    invitee = update.effective_user

    inviter_id = game_manager.get_invite(invitee.id)
    if not inviter_id:
        await update.message.reply_text("⚠️ You have no pending game invite.")
        return

    game_manager.remove_invite(invitee.id)

    # Create the session (player1 = inviter, player2 = invitee)
    session = game_manager.create_session(
        player1_id=inviter_id,
        player2_id=invitee.id,
    )

    # Notify invitee
    await update.message.reply_text(
        "🎮 Game started! You are *Player 2* (Guesser this round).\n"
        "Wait for Player 1 to send their voice message!",
        parse_mode="Markdown",
    )

    # Notify inviter — it's their turn to speak
    try:
        await context.bot.send_message(
            chat_id=inviter_id,
            text=(
                f"🎮 *{invitee.first_name}* accepted! Game started!\n\n"
                "You are *Player 1* (Sender this round).\n"
                "🎙️ Send me a voice message to challenge them!"
            ),
            parse_mode="Markdown",
        )
    except Forbidden:
        pass  # inviter will see it when they next interact

    logger.info(
        "Game %s started: player1=%s vs player2=%s",
        session.game_id, inviter_id, invitee.id,
    )


# ---------------------------------------------------------------------------
# /decline
# ---------------------------------------------------------------------------

async def decline_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    invitee = update.effective_user

    inviter_id = game_manager.get_invite(invitee.id)
    if not inviter_id:
        await update.message.reply_text("⚠️ You have no pending game invite.")
        return

    game_manager.remove_invite(invitee.id)
    await update.message.reply_text("❌ Invite declined.")

    try:
        await context.bot.send_message(
            chat_id=inviter_id,
            text=f"❌ *{invitee.first_name}* declined your game invite.",
            parse_mode="Markdown",
        )
    except Forbidden:
        pass


# ---------------------------------------------------------------------------
# /score
# ---------------------------------------------------------------------------

async def score_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    session = game_manager.get_session(user.id)

    if not session:
        await update.message.reply_text("⚠️ You're not in an active game.")
        return

    # Fetch names for display
    try:
        p1 = await context.bot.get_chat(session.player1_id)
        p2 = await context.bot.get_chat(session.player2_id)
        name1 = p1.first_name
        name2 = p2.first_name
    except Exception:
        name1, name2 = "Player 1", "Player 2"

    await update.message.reply_text(
        f"📊 *Round {session.round}*\n\n"
        + session.score_line(name1, name2),
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# /endgame
# ---------------------------------------------------------------------------

async def endgame_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    session = game_manager.get_session(user.id)

    if not session:
        await update.message.reply_text("⚠️ You're not in an active game.")
        return

    # Fetch names for the final score
    try:
        p1 = await context.bot.get_chat(session.player1_id)
        p2 = await context.bot.get_chat(session.player2_id)
        name1 = p1.first_name
        name2 = p2.first_name
    except Exception:
        name1, name2 = "Player 1", "Player 2"

    final_score = session.score_line(name1, name2)
    other_id = (
        session.player2_id if user.id == session.player1_id else session.player1_id
    )

    game_manager.end_session(session.game_id)

    msg = (
        f"🏁 Game ended by *{user.first_name}*!\n\n"
        f"*Final Score:*\n{final_score}\n\n"
        "Thanks for playing! Start a new game anytime with /game."
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

    try:
        await context.bot.send_message(
            chat_id=other_id, text=msg, parse_mode="Markdown"
        )
    except Forbidden:
        pass

    logger.info("Game %s ended by user=%s", session.game_id, user.id)
