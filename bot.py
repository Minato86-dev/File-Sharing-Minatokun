import asyncio
import signal
import sys
from datetime import datetime

from aiohttp import web
from pyrogram import Client
from pyrogram.enums import ParseMode
import pyromod.listen

from config import (
    API_HASH, API_ID, LOGGER, BOT_TOKEN, BOT_WORKERS,
    FORCE_SUB_CHANNELS, CHANNEL_ID, PORT,
)


class Bot(Client):
    def __init__(self):
        super().__init__(
            name="Bot",
            api_hash=API_HASH,
            api_id=API_ID,
            plugins={"root": "plugins"},
            workers=BOT_WORKERS,
            bot_token=BOT_TOKEN,
        )
        self.LOGGER = LOGGER

    async def start(self):
        await super().start()

        me           = await self.get_me()
        self.uptime  = datetime.now()
        self.username = me.username
        self.namebot  = me.first_name

        # ── Force-sub channels: cache invite links ─────────────────────────
        # invite_links is a dict: {channel_id: invite_link}
        self.invite_links: dict[int, str] = {}

        for channel_id in FORCE_SUB_CHANNELS:
            try:
                chat = await self.get_chat(channel_id)
                link = chat.invite_link
                if not link:
                    link = await self.export_chat_invite_link(channel_id)
                self.invite_links[channel_id] = link
                self.LOGGER(__name__).info(f"Force-sub channel ready: {channel_id} → {link}")
            except Exception as e:
                self.LOGGER(__name__).warning(
                    f"Could not get invite link for force-sub channel {channel_id}: {e}"
                )
                self.LOGGER(__name__).warning(
                    "Make sure the bot is admin with 'Invite Users via Link' permission in that channel."
                )
                sys.exit(1)

        # ── DB channel check ───────────────────────────────────────────────
        try:
            self.db_channel = await self.get_chat(CHANNEL_ID)
            test = await self.send_message(chat_id=self.db_channel.id, text="Test Message")
            await test.delete()
        except Exception as e:
            self.LOGGER(__name__).warning(e)
            self.LOGGER(__name__).warning(
                f"Make sure the bot is admin in the DB channel. Current CHANNEL_ID: {CHANNEL_ID}"
            )
            sys.exit(1)

        self.set_parse_mode(ParseMode.HTML)
        self.deletemsg: list = []

        self.LOGGER(__name__).info(
            f"Bot started!\n┌ Name: {self.namebot}\n└ Username: @{self.username}"
        )

        # ── Web server ─────────────────────────────────────────────────────
        from plugins import web_server
        self.app = web.AppRunner(await web_server())
        await self.app.setup()
        self.site = web.TCPSite(self.app, "0.0.0.0", PORT)
        await self.site.start()
        self.LOGGER(__name__).info(f"Web server started on port {PORT}")

    async def stop(self, *args):
        await super().stop()
        self.LOGGER(__name__).info("Bot stopped.")

    async def shutdown(self, stop_event: asyncio.Event):
        """Gracefully shut down web server and bot."""
        self.LOGGER(__name__).info("Shutdown signal received. Stopping...")
        if hasattr(self, "site"):
            await self.site.stop()
            self.LOGGER(__name__).info("Web server stopped.")
        await self.stop()
        stop_event.set()


async def main():
    bot        = Bot()
    stop_event = asyncio.Event()

    await bot.start()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(
            sig,
            lambda: asyncio.create_task(bot.shutdown(stop_event))
        )

    await stop_event.wait()  # Block until shutdown is triggered


if __name__ == "__main__":
    asyncio.run(main())