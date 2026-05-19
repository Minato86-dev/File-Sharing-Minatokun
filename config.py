import os
import logging
from logging.handlers import RotatingFileHandler

import dotenv
from os import getenv

dotenv.load_dotenv('config.env')


# ── Helpers ────────────────────────────────────────────────────────────────────

def _require(key: str) -> str:
    """Return env value or raise if missing/empty."""
    val = getenv(key, "").strip()
    if not val:
        raise ValueError(f"Required environment variable '{key}' is not set!")
    return val

def _require_int(key: str) -> int:
    try:
        return int(_require(key))
    except ValueError:
        raise ValueError(f"Environment variable '{key}' must be a valid integer.")


# ── Core credentials ───────────────────────────────────────────────────────────

API_ID      = _require_int("API_ID")
API_HASH    = _require("API_HASH")
BOT_TOKEN   = _require("BOT_TOKEN")
CHANNEL_ID  = _require_int("CHANNEL_ID")
OWNER_ID    = _require_int("OWNER_ID")

# ── Optional / defaulted ───────────────────────────────────────────────────────

PORT        = getenv("PORT", "8080")
DB_URI      = getenv("DATABASE_URL", "")
DB_NAME     = getenv("DATABASE_NAME", "FileCopying")

# ── Multiple Force-Sub Channels ────────────────────────────────────────────────
# Set one or more channel IDs separated by spaces, e.g.:
#   FORCE_SUB_CHANNELS=-100123 -100456 -100789
# Legacy single-value key is also supported as a fallback.

def _parse_force_sub_channels() -> list[int]:
    """Return a list of force-sub channel IDs (may be empty if feature is off)."""
    # New multi-value key
    raw = getenv("FORCE_SUB_CHANNELS", "").strip()
    if raw:
        ids = []
        for part in raw.split():
            try:
                ids.append(int(part))
            except ValueError:
                raise ValueError(f"FORCE_SUB_CHANNELS contains invalid integer: '{part}'")
        return ids

    # Legacy single-value fallback
    legacy = getenv("FORCE_SUB_CHANNEL", "0").strip()
    val = int(legacy) if legacy else 0
    return [val] if val else []

FORCE_SUB_CHANNELS: list[int] = _parse_force_sub_channels()

# Keep a single convenience value for backward-compat (first channel or 0)
FORCE_SUB_CHANNEL: int = FORCE_SUB_CHANNELS[0] if FORCE_SUB_CHANNELS else 0

# ── Timing & behaviour ─────────────────────────────────────────────────────────

FILE_AUTO_DELETE       = int(getenv("FILE_AUTO_DELETE", "600"))
BOT_WORKERS            = int(getenv("TG_BOT_WORKERS", "4"))

# ── Messages ───────────────────────────────────────────────────────────────────

START_MSG = getenv(
    "START_MESSAGE",
    "Hello {first}\n\nI share files so users can access them via link."
)

FORCE_MSG = getenv(
    "FORCE_SUB_MESSAGE",
    "Hello {first}\n\n<b>You need to join my channel(s) to use me.\n\nKindly join all the channels below.</b>"
)

CUSTOM_CAPTION  = getenv("CUSTOM_CAPTION", None)
USER_REPLY_TEXT = getenv("USER_REPLY_TEXT", "❌ Don't send me messages directly — I'm a file-share bot!")
BOT_STATS_TEXT  = "<b>BOT UPTIME</b>\n{uptime}"

# ── Feature flags ──────────────────────────────────────────────────────────────

PROTECT_CONTENT        = getenv("PROTECT_CONTENT", "False") == "True"
DISABLE_CHANNEL_BUTTON = getenv("DISABLE_CHANNEL_BUTTON", "False") == "True"

# ── Admins ─────────────────────────────────────────────────────────────────────

try:
    ADMINS = [int(x) for x in getenv("ADMINS", "").split() if x]
except ValueError:
    raise Exception("ADMINS list contains a non-integer value.")

if OWNER_ID not in ADMINS:
    ADMINS.append(OWNER_ID)

# ── Logging ────────────────────────────────────────────────────────────────────

LOG_FILE_NAME = "filecopying.txt"

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s - %(levelname)s] - %(name)s - %(message)s",
    datefmt="%d-%b-%y %H:%M:%S",
    handlers=[
        RotatingFileHandler(LOG_FILE_NAME, maxBytes=50_000_000, backupCount=10),
        logging.StreamHandler(),
    ],
)
logging.getLogger("pyrogram").setLevel(logging.WARNING)


def LOGGER(name: str) -> logging.Logger:
    return logging.getLogger(name)