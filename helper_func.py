import base64
import logging
import re
import asyncio

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors.exceptions.bad_request_400 import UserNotParticipant
from pyrogram.errors import FloodWait

from config import FORCE_SUB_CHANNELS, ADMINS, CHANNEL_ID

logger = logging.getLogger(__name__)


# ── Force-sub check ────────────────────────────────────────────────────────────

async def is_subscribed(filter, client, update):
    """
    Returns True if the user has joined ALL force-sub channels.
    Admins always pass.
    """
    if not FORCE_SUB_CHANNELS:
        return True

    user_id = update.from_user.id
    if user_id in ADMINS:
        return True

    for channel_id in FORCE_SUB_CHANNELS:
        try:
            member = await client.get_chat_member(chat_id=channel_id, user_id=user_id)
            if member.status not in (
                ChatMemberStatus.OWNER,
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.MEMBER,
            ):
                return False
        except UserNotParticipant:
            return False
        except Exception as e:
            logger.warning(f"Error checking subscription for channel {channel_id}: {e}")
            return False

    return True


# ── Encoding helpers ───────────────────────────────────────────────────────────

async def encode(string: str) -> str:
    string_bytes  = string.encode("ascii")
    base64_bytes  = base64.urlsafe_b64encode(string_bytes)
    return base64_bytes.decode("ascii").strip("=")


async def decode(base64_string: str) -> str:
    # Strip and re-pad to handle links generated before padding was removed
    base64_string = base64_string.strip("=")
    padded        = base64_string + "=" * (-len(base64_string) % 4)
    string_bytes  = base64.urlsafe_b64decode(padded.encode("ascii"))
    return string_bytes.decode("ascii")


# ── Message fetching ───────────────────────────────────────────────────────────

async def get_messages(client, message_ids: list) -> list:
    messages      = []
    total_fetched = 0

    while total_fetched < len(message_ids):
        batch = message_ids[total_fetched: total_fetched + 200]
        try:
            msgs = await client.get_messages(
                chat_id=client.db_channel.id,
                message_ids=batch,
            )
        except FloodWait as e:
            logger.warning(f"FloodWait in get_messages: sleeping {e.value}s")
            await asyncio.sleep(e.value)
            msgs = await client.get_messages(
                chat_id=client.db_channel.id,
                message_ids=batch,
            )
        except Exception as e:
            logger.error(f"Failed to fetch messages batch: {e}", exc_info=True)
            msgs = []

        total_fetched += len(batch)
        messages.extend(msgs)

    return messages


async def get_message_id(client, message) -> int:
    if message.forward_from_chat:
        if message.forward_from_chat.id == client.db_channel.id:
            return message.forward_from_message_id
        return 0

    if message.forward_sender_name:
        return 0

    if message.text:
        pattern = r"https://t.me/(?:c/)?(.*)/(\d+)"
        matches = re.match(pattern, message.text)
        if not matches:
            return 0
        ch_id  = matches.group(1)
        msg_id = int(matches.group(2))
        if ch_id.isdigit():
            if f"-100{ch_id}" == str(CHANNEL_ID):
                return msg_id
        else:
            if ch_id == client.db_channel.username:
                return msg_id

    return 0


# ── Time formatting ────────────────────────────────────────────────────────────

def get_readable_time(seconds: int) -> str:
    count          = 0
    up_time        = ""
    time_list      = []
    time_suffix    = ["s", "m", "h", "days"]

    while count < 4:
        count += 1
        remainder, result = divmod(seconds, 60) if count < 3 else divmod(seconds, 24)
        if seconds == 0 and remainder == 0:
            break
        time_list.append(int(result))
        seconds = int(remainder)

    for i, val in enumerate(time_list):
        time_list[i] = f"{val}{time_suffix[i]}"

    if len(time_list) == 4:
        up_time += f"{time_list.pop()}, "

    time_list.reverse()
    up_time += ":".join(time_list)
    return up_time


# ── Filter ─────────────────────────────────────────────────────────────────────

subscribed = filters.create(is_subscribed)