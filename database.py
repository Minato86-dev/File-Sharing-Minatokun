import logging
from datetime import datetime

import motor.motor_asyncio
import dns.resolver

from config import DB_URI, DB_NAME

# Force Google DNS to avoid resolution issues in some environments
dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
dns.resolver.default_resolver.nameservers = ["8.8.8.8"]

logger = logging.getLogger(__name__)

# ── Connection ─────────────────────────────────────────────────────────────────

dbclient  = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
database  = dbclient[DB_NAME]
user_data = database["users"]


# ── User helpers ───────────────────────────────────────────────────────────────

async def present_user(user_id: int) -> bool:
    user = await user_data.find_one({"_id": user_id})
    return bool(user)


async def add_user(user_id: int, username: str = None) -> None:
    """Insert a new user record with metadata if not already present."""
    if not await present_user(user_id):
        await user_data.insert_one({
            "_id":       user_id,
            "username":  username,
            "join_date": datetime.utcnow(),
            "is_banned": False,
        })


async def full_userbase() -> list[int]:
    """Return a list of all non-banned user IDs."""
    user_ids = []
    async for doc in user_data.find({"is_banned": {"$ne": True}}):
        user_ids.append(doc["_id"])
    return user_ids


async def del_user(user_id: int) -> None:
    await user_data.delete_one({"_id": user_id})


# ── Ban helpers ────────────────────────────────────────────────────────────────

async def ban_user(user_id: int) -> None:
    await user_data.update_one(
        {"_id": user_id},
        {"$set": {"is_banned": True}},
        upsert=True,
    )


async def unban_user(user_id: int) -> None:
    await user_data.update_one(
        {"_id": user_id},
        {"$set": {"is_banned": False}},
    )


async def is_banned(user_id: int) -> bool:
    user = await user_data.find_one({"_id": user_id})
    if not user:
        return False
    return user.get("is_banned", False)


async def banned_users() -> list[int]:
    ids = []
    async for doc in user_data.find({"is_banned": True}):
        ids.append(doc["_id"])
    return ids
    