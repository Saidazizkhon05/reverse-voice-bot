# 🔄 Reverse Voice Bot

A dead-simple Telegram bot that receives a voice message (or audio file) and
replies with the same audio played **in reverse**.

---

## Project Structure

```
reverse-voice-bot/
├── bot.py            ← Entry point. All handlers live here.
├── config.py         ← Reads BOT_TOKEN and other settings from env / .env
├── requirements.txt  ← Python dependencies
├── .env.example      ← Copy to .env and fill in your token
└── .gitignore        ← Keeps .env and cache files out of git
```

---

## How It Works

```
User sends voice → Bot downloads OGG file
                 → pydub reverses audio in memory
                 → Bot sends reversed OGG back as voice note
```

| File | What it does |
|------|-------------|
| `bot.py` | Registers Telegram handlers and glues everything together |
| `config.py` | Single source of truth for settings — extend this when adding features |
| `reverse_audio()` | Pure function in `bot.py` — takes bytes in, returns reversed bytes |

---

## Prerequisites

| Tool | Why |
|------|-----|
| **Python 3.10+** | Language runtime |
| **ffmpeg** | Required by `pydub` to encode/decode audio |
| **Telegram Bot Token** | Get one free from [@BotFather](https://t.me/BotFather) |

### Install ffmpeg

**macOS**
```bash
brew install ffmpeg
```

**Ubuntu / Debian**
```bash
sudo apt update && sudo apt install ffmpeg -y
```

**Windows**
Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add the `bin/` folder to your `PATH`.

---

## Quick Start

### 1 · Get a Bot Token from BotFather

1. Open Telegram and search for **@BotFather**.
2. Send `/newbot` and follow the prompts.
3. Copy the token you receive (looks like `123456:ABC-DEF1234…`).

### 2 · Clone & set up the project

```bash
# Navigate to the project folder (it already exists if you got this README with the code)
cd reverse-voice-bot

# Create and activate a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3 · Configure the token

```bash
cp .env.example .env
# Open .env and replace "your_token_here" with your actual token
```

Or set it directly in your shell (no .env file needed):

```bash
export BOT_TOKEN="123456:ABC-DEF1234..."
```

### 4 · Run the bot

```bash
python bot.py
```

You should see:
```
2026-... | INFO     | __main__ | Bot is running. Press Ctrl+C to stop.
```

### 5 · Test it

1. Open Telegram and search for **your bot's username**.
2. Send `/start` — the bot should greet you.
3. Record and send a voice message.
4. Within a few seconds, you'll receive the reversed version. 🎉

---

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Greeting + feature overview |
| `/help` | Usage tips |

---

## Supported Media Types

| Type | Notes |
|------|-------|
| Voice message | Native Telegram voice note (OGG/Opus) |
| Audio file | MP3, WAV, FLAC, etc. uploaded as audio |
| Document (audio) | Audio sent as a file/document attachment |

---

## Adding New Features

The codebase is intentionally kept small so it's easy to extend.
Here are natural next steps:

| Feature | Where to add it |
|---------|----------------|
| Speed up / slow down audio | Add `/speed` command in `bot.py`, new handler |
| Echo / reverb effect | `pydub.effects` has helpers; add a new handler |
| Pitch shifting | Use `pydub` or `librosa`; new handler + button |
| Inline keyboard buttons | Use `InlineKeyboardMarkup` in any reply |
| Rate limiting per user | Add a dict in `bot.py` tracking last-request time |
| Persistent settings | Add a `database.py` module (SQLite via `aiosqlite`) |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `KeyError: 'BOT_TOKEN'` | Make sure `.env` exists or `export BOT_TOKEN=…` is set |
| `FileNotFoundError: ffmpeg` | Install ffmpeg (see Prerequisites above) |
| Bot doesn't respond | Check that the bot is running and the token is correct |
| Audio sounds garbled | Make sure ffmpeg is up to date (`brew upgrade ffmpeg`) |

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `python-telegram-bot` | 21.x | Telegram Bot API async wrapper |
| `pydub` | 0.25.x | Audio loading, reversing, and exporting |
| `python-dotenv` | 1.x | Load `.env` files automatically |
| `ffmpeg` (system) | any | Audio codec support for pydub |
