"""
game.py
-------
All game state lives here. Nothing Telegram-specific — pure data and logic.

Classes:
    GameState   — enum-like constants for the current phase of a round
    GameSession — data for one active game between two players
    GameManager — singleton that owns all active sessions
"""

from dataclasses import dataclass, field
from uuid import uuid4


# ---------------------------------------------------------------------------
# State constants
# ---------------------------------------------------------------------------

class GameState:
    WAITING_FOR_VOICE    = "waiting_for_voice"     # sender's turn to speak
    WAITING_FOR_GUESS    = "waiting_for_guess"     # guesser's turn to respond
    WAITING_FOR_JUDGMENT = "waiting_for_judgment"  # sender taps ✅ or ❌


# ---------------------------------------------------------------------------
# GameSession
# ---------------------------------------------------------------------------

@dataclass
class GameSession:
    """Holds all state for a single game between two players."""

    game_id:    str
    player1_id: int   # the original inviter (stays constant throughout)
    player2_id: int   # the original invitee (stays constant throughout)

    # Scores — indexed by user_id for easy lookup
    scores: dict = field(default_factory=dict)

    # Who is playing which role THIS round (swaps each round)
    sender_id:  int = 0
    guesser_id: int = 0

    # Current phase of the round
    state: str = GameState.WAITING_FOR_VOICE

    # Round counter (starts at 1)
    round: int = 1

    # file_id of the reversed audio we sent to the guesser (stored so we
    # can include it in the judgment message for context)
    challenge_file_id: str = None

    def __post_init__(self):
        # Default: player1 sends first
        if not self.sender_id:
            self.sender_id  = self.player1_id
        if not self.guesser_id:
            self.guesser_id = self.player2_id
        # Initialise scores
        self.scores.setdefault(self.player1_id, 0)
        self.scores.setdefault(self.player2_id, 0)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def score_line(self, name1: str, name2: str) -> str:
        """Return a human-readable score summary."""
        s1 = self.scores[self.player1_id]
        s2 = self.scores[self.player2_id]
        return f"🏆 Score — {name1}: {s1}  |  {name2}: {s2}"

    def swap_roles(self) -> None:
        """Swap sender ↔ guesser and advance the round counter."""
        self.sender_id, self.guesser_id = self.guesser_id, self.sender_id
        self.round += 1
        self.state  = GameState.WAITING_FOR_VOICE
        self.challenge_file_id = None

    def award_point(self, user_id: int) -> None:
        """Give one point to *user_id*."""
        self.scores[user_id] = self.scores.get(user_id, 0) + 1


# ---------------------------------------------------------------------------
# GameManager
# ---------------------------------------------------------------------------

class GameManager:
    """
    Central registry for all active games and pending invites.

    Usage (module-level singleton):
        from game import game_manager
        session = game_manager.get_session(user_id)
    """

    def __init__(self):
        # game_id  → GameSession
        self._sessions: dict[str, GameSession] = {}

        # user_id  → game_id  (each user can only be in one game at a time)
        self._user_to_game: dict[int, str] = {}

        # invitee_id → inviter_id  (pending /game invites waiting for /accept)
        self._pending_invites: dict[int, int] = {}

    # ------------------------------------------------------------------
    # Invite management
    # ------------------------------------------------------------------

    def add_invite(self, inviter_id: int, invitee_id: int) -> None:
        self._pending_invites[invitee_id] = inviter_id

    def get_invite(self, invitee_id: int) -> int | None:
        """Return the inviter's user_id, or None if no pending invite."""
        return self._pending_invites.get(invitee_id)

    def remove_invite(self, invitee_id: int) -> None:
        self._pending_invites.pop(invitee_id, None)

    # ------------------------------------------------------------------
    # Session management
    # ------------------------------------------------------------------

    def create_session(self, player1_id: int, player2_id: int) -> GameSession:
        """Create a new game session and register both players."""
        game_id = str(uuid4())
        session = GameSession(
            game_id=game_id,
            player1_id=player1_id,
            player2_id=player2_id,
        )
        self._sessions[game_id] = session
        self._user_to_game[player1_id] = game_id
        self._user_to_game[player2_id] = game_id
        return session

    def get_session(self, user_id: int) -> GameSession | None:
        """Return the active session for *user_id*, or None."""
        game_id = self._user_to_game.get(user_id)
        return self._sessions.get(game_id) if game_id else None

    def end_session(self, game_id: str) -> None:
        """Remove a session and unlink both players."""
        session = self._sessions.pop(game_id, None)
        if session:
            self._user_to_game.pop(session.player1_id, None)
            self._user_to_game.pop(session.player2_id, None)

    def is_in_game(self, user_id: int) -> bool:
        return user_id in self._user_to_game


# Module-level singleton — import this everywhere
game_manager = GameManager()
