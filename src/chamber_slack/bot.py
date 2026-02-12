"""Main Slack bot application using Slack Bolt.

Registers slash commands, starts the alert engine, and handles
Socket Mode or HTTP mode depending on configuration.
"""

import asyncio
import logging
import os
from typing import Optional

from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
from slack_bolt.async_app import AsyncApp

from .alerts import AlertConfig, AlertEngine
from .chamber_client import ChamberClient
from .commands import handle_alerts, handle_cost, handle_jobs, handle_status
from .formatters import format_alert_notification, format_daily_digest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


class ChamberBot:
    """Chamber Slack Bot application."""

    def __init__(
        self,
        slack_bot_token: str,
        slack_signing_secret: str,
        slack_app_token: Optional[str] = None,
        chamber_api_url: str = "https://api.usechamber.io",
        chamber_api_key: str = "mock-key",
        database_path: str = "./chamber_bot.db",
        alert_check_interval: int = 300,
    ):
        self.slack_bot_token = slack_bot_token
        self.slack_app_token = slack_app_token
        self.alert_check_interval = alert_check_interval

        self.app = AsyncApp(token=slack_bot_token, signing_secret=slack_signing_secret)
        self.chamber_client = ChamberClient(chamber_api_url, chamber_api_key)
        self.alert_config = AlertConfig(database_path)
        self.alert_engine = AlertEngine(self.chamber_client, self.alert_config)

        self._register_handlers()
        logger.info("Chamber Slack Bot initialized")

    def _register_handlers(self):
        """Register all slash command and event handlers."""

        @self.app.command("/chamber-status")
        async def status_command(ack, respond, command):
            await handle_status(ack, respond, command, self.chamber_client)

        @self.app.command("/chamber-jobs")
        async def jobs_command(ack, respond, command):
            await handle_jobs(ack, respond, command, self.chamber_client)

        @self.app.command("/chamber-cost")
        async def cost_command(ack, respond, command):
            await handle_cost(ack, respond, command, self.chamber_client)

        @self.app.command("/chamber-alert")
        async def alert_command(ack, respond, command):
            await handle_alerts(ack, respond, command, self.alert_config)

        @self.app.event("app_home_opened")
        async def update_home_tab(client, event, logger):
            try:
                await client.views_publish(
                    user_id=event["user"],
                    view={
                        "type": "home",
                        "blocks": [
                            {
                                "type": "header",
                                "text": {
                                    "type": "plain_text",
                                    "text": "Chamber GPU Management",
                                },
                            },
                            {
                                "type": "section",
                                "text": {
                                    "type": "mrkdwn",
                                    "text": (
                                        "Welcome to the Chamber Slack Bot! Monitor your GPU "
                                        "infrastructure and get real-time alerts.\n\n"
                                        "*Available Commands:*\n"
                                        "• `/chamber-status` — Cluster GPU utilization\n"
                                        "• `/chamber-jobs` — Active training jobs\n"
                                        "• `/chamber-cost` — Spend and forecast\n"
                                        "• `/chamber-alert` — Configure alert settings"
                                    ),
                                },
                            },
                            {"type": "divider"},
                            {
                                "type": "section",
                                "text": {
                                    "type": "mrkdwn",
                                    "text": (
                                        "*Active Alert Types:*\n"
                                        "• Idle GPUs (allocated but underutilized)\n"
                                        "• OOM kills (GPU out-of-memory)\n"
                                        "• Job completions and failures\n"
                                        "• Cost budget warnings\n"
                                        "• Daily infrastructure digest"
                                    ),
                                },
                            },
                            {
                                "type": "context",
                                "elements": [
                                    {
                                        "type": "mrkdwn",
                                        "text": "Powered by Chamber | usechamber.io",
                                    }
                                ],
                            },
                        ],
                    },
                )
            except Exception as e:
                logger.error("Error publishing home tab: %s", e)

        logger.info("Registered all command handlers")

    async def start_alert_monitoring(self):
        """Initialize DB and start the alert engine."""
        await self.alert_config.initialize()
        await self.alert_engine.start(self.alert_check_interval)
        asyncio.create_task(self._alert_notification_loop())
        asyncio.create_task(self._digest_loop())
        logger.info("Alert monitoring started")

    async def _alert_notification_loop(self):
        """Periodically check for alerts and send to configured channels."""
        while True:
            try:
                alerts = await self.alert_engine.check_now()
                if alerts:
                    channels = await self.alert_config.get_notification_channels()
                    for alert in alerts:
                        for channel_id, alert_types in channels.items():
                            if alert.alert_type in alert_types or "all" in alert_types:
                                try:
                                    blocks = format_alert_notification(alert)
                                    await self.app.client.chat_postMessage(
                                        channel=channel_id, blocks=blocks
                                    )
                                except Exception as e:
                                    logger.error("Error sending alert to %s: %s", channel_id, e)
            except Exception:
                logger.exception("Error in alert notification loop")
            await asyncio.sleep(self.alert_check_interval)

    async def _digest_loop(self):
        """Check once per minute if the daily digest should be sent."""
        while True:
            try:
                config = await self.alert_config.get_config()
                if await self.alert_engine.digest_generator.should_send(config):
                    blocks = await self.alert_engine.digest_generator.generate()
                    channels = await self.alert_config.get_notification_channels()
                    for channel_id, alert_types in channels.items():
                        if "all" in alert_types or "digest" in alert_types:
                            try:
                                await self.app.client.chat_postMessage(
                                    channel=channel_id, blocks=blocks
                                )
                                logger.info("Sent daily digest to %s", channel_id)
                            except Exception as e:
                                logger.error("Error sending digest to %s: %s", channel_id, e)
            except Exception:
                logger.exception("Error in digest loop")
            await asyncio.sleep(60)

    async def start_socket_mode(self):
        """Start the bot in Socket Mode."""
        if not self.slack_app_token:
            raise ValueError("SLACK_APP_TOKEN required for Socket Mode")
        handler = AsyncSocketModeHandler(self.app, self.slack_app_token)
        logger.info("Starting bot in Socket Mode...")
        await handler.start_async()

    async def stop(self):
        """Gracefully stop the bot."""
        logger.info("Stopping bot...")
        await self.alert_engine.stop()
        logger.info("Bot stopped")


async def main():
    """Entry point — load config from env and start the bot."""
    slack_bot_token = os.getenv("SLACK_BOT_TOKEN")
    slack_signing_secret = os.getenv("SLACK_SIGNING_SECRET")
    slack_app_token = os.getenv("SLACK_APP_TOKEN")

    if not slack_bot_token or not slack_signing_secret:
        raise ValueError("SLACK_BOT_TOKEN and SLACK_SIGNING_SECRET must be set")

    bot = ChamberBot(
        slack_bot_token=slack_bot_token,
        slack_signing_secret=slack_signing_secret,
        slack_app_token=slack_app_token,
        chamber_api_url=os.getenv("CHAMBER_API_URL", "https://api.usechamber.io"),
        chamber_api_key=os.getenv("CHAMBER_API_KEY", "mock-key"),
        database_path=os.getenv("DATABASE_PATH", "./chamber_bot.db"),
        alert_check_interval=int(os.getenv("ALERT_CHECK_INTERVAL_SECONDS", "300")),
    )

    await bot.start_alert_monitoring()
    await bot.start_socket_mode()


if __name__ == "__main__":
    asyncio.run(main())
