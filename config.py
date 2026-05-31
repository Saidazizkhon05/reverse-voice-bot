"""
config.py
---------
Central place for all bot configuration.

Set the BOT_TOKEN environment variable before running the bot:

    export BOT_TOKEN="your_token_here"

Or create a .env file (see .env.example) and python-dotenv will load it.
"""

import os
from dotenv import load_dotenv

# Load variables from a .env file if present (does nothing if file is missing)
load_dotenv()

# ---------------------------------------------------------------------------
# Required settings
# ---------------------------------------------------------------------------

BOT_TOKEN: str = os.environ["BOT_TOKEN"]  # raises KeyError if not set — intentional


# ---------------------------------------------------------------------------
# Optional settings (extend here as the bot grows)
# ---------------------------------------------------------------------------

# Maximum file size in bytes the bot will attempt to process (default: 20 MB)
# Telegram's limit for bots downloading files is 20 MB anyway.
MAX_FILE_SIZE: int = int(os.getenv("MAX_FILE_SIZE", 20 * 1024 * 1024))
