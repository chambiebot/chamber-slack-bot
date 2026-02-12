"""Main Slack bot application using Slack Bolt."""

import asyncio
import logging
import os
from typing import Optional

from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

from .chamber_client import ChamberClient
from .alerts import AlertConfig, AlertEngine
from .commands import handle_status, handle_jobs, handle_cost, handle_alerts
from .formatters import format_alert_notification

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


class ChamberBot:
    """Chamber Slack Bot application."""
    
    def __init__(
        self,
        slack_bot_token: str,
        slack_signing_secret: str,
        slack_app_token: Optional[str],
        chamber_api_url: str,
        chamber_api_key: str,
        database_path: str,
        alert_check_interval: int = 300
    ):
        """Initialize the bot."""
        self.slack_bot_token = slack_bot_token
        self.slack_app_token = slack_app_token
        self.alert_check_interval = alert_check_interval
        
        # Initialize Slack app
        self.app = AsyncApp(
            token=slack_bot_token,
            signing_secret=slack_signing_secret
        )
        
        # Initialize Chamber client
        self.chamber_client = ChamberClient(chamber_api_url, chamber_api_key)
        
        # Initialize alert system
        self.alert_config = AlertConfig(database_path)
        self.alert_engine = AlertEngine(self.chamber_client, self.alert_config)
        
        # Register command handlers
        self._register_handlers()
        
        logger.info("Chamber Slack Bot initialized")
    
    def _register_handlers(self):
        """Register Slack command handlers."""
        
        # /chamber-status command
        @self.app.command("/chamber-status")
        async def status_command(ack, respond, command):
            await handle_status(ack, respond, self.chamber_client)
        
        # /chamber-jobs command
        @self.app.command("/chamber-jobs")
        async def jobs_command(ack, respond, command):
            await handle_jobs(ack, respond, self.chamber_client)
        
        # /chamber-cost command
        @self.app.command("/chamber-cost")
        async def cost_command(ack, respond, command):
            await handle_cost(ack, respond, self.chamber_client)
        
        # /chamber-alert command
        @self.app.command("/chamber-alert")
        async def alert_command(ack, respond, command):
            await handle_alerts(ack, respond, command, self.alert_config)
        
        # Home tab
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
                                    "text": "🖥️ Chamber GPU Management"
                                }
                            },
                            {
                                "type": "section",
                                "text": {
                                    "type": "mrkdwn",
                                    "text": "Welcome to the Chamber Slack Bot! Monitor your GPU infrastructure and get real-time alerts."
                                }
                            },
                            {"type": "divider"},
                            {
                                "type": "section",
                                "text": {
                                    "type": "mrkdwn",
                                    "text": "*Available Commands:*\n\n"
                                            "• `/chamber-status` - Show cluster GPU utilization\n"
                                            "• `/chamber-jobs` - List active training jobs\n"
                                            "• `/chamber-cost` - View current spend and forecast\n"
                                            "• `/chamber-alert` - Configure alert settings"
                                }
                            },
                            {"type": "divider"},
                            {
                                "type": "section",
                                "text": {
                                    "type": "mrkdwn",
                                    "text": "*🔔 Active Alerts:*\n"
                                            "The bot will automatically notify you about:\n"
                                            "• Idle GPUs (allocated but underutilized)\n"
                                            "• Job completions and failures\n"
                                            "• Cost budget warnings\n"
                                            "• OOM and infrastructure issues"
                                }
                            }
                        ]
                    }
                )
            except Exception as e:
                logger.error(f"Error publishing home tab: {e}")
        
        logger.info("Registered command handlers")
    
    async def start_alert_monitoring(self):
        """Start the alert monitoring engine."""
        await self.alert_config.initialize()
        await self.alert_engine.start(self.alert_check_interval)
        
        # Set up alert notification callback
        asyncio.create_task(self._alert_notification_loop())
        
        logger.info("Alert monitoring started")
    
    async def _alert_notification_loop(self):
        """Loop to send alert notifications to Slack."""
        while True:
            try:
                # Check for new alerts
                alerts = await self.alert_engine.check_now()
                
                if alerts:
                    # Get notification channels
                    channels = await self.alert_config.get_notification_channels()
                    
                    # If no channels configured, use a default (or skip)
                    if not channels:
                        logger.warning("No notification channels configured")
                    else:
                        # Send alerts to appropriate channels
                        for alert in alerts:
                            for channel_id, alert_types in channels.items():
                                if alert.alert_type in alert_types or "all" in alert_types:
                                    try:
                                        blocks = format_alert_notification(alert)
                                        await self.app.client.chat_postMessage(
                                            channel=channel_id,
                                            blocks=blocks
                                        )
                                        logger.info(f"Sent {alert.alert_type} alert to {channel_id}")
                                    except Exception as e:
                                        logger.error(f"Error sending alert to {channel_id}: {e}")
                
            except Exception as e:
                logger.error(f"Error in alert notification loop: {e}", exc_info=True)
            
            # Wait before next check
            await asyncio.sleep(self.alert_check_interval)
    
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
    """Main entry point."""
    # Load configuration from environment
    slack_bot_token = os.getenv("SLACK_BOT_TOKEN")
    slack_signing_secret = os.getenv("SLACK_SIGNING_SECRET")
    slack_app_token = os.getenv("SLACK_APP_TOKEN")
    
    chamber_api_url = os.getenv("CHAMBER_API_URL", "https://api.usechamber.io")
    chamber_api_key = os.getenv("CHAMBER_API_KEY", "mock-key")
    
    database_path = os.getenv("DATABASE_PATH", "./chamber_bot.db")
    alert_check_interval = int(os.getenv("ALERT_CHECK_INTERVAL_SECONDS", "300"))
    
    if not slack_bot_token or not slack_signing_secret:
        raise ValueError("SLACK_BOT_TOKEN and SLACK_SIGNING_SECRET must be set")
    
    # Create and start bot
    bot = ChamberBot(
        slack_bot_token=slack_bot_token,
        slack_signing_secret=slack_signing_secret,
        slack_app_token=slack_app_token,
        chamber_api_url=chamber_api_url,
        chamber_api_key=chamber_api_key,
        database_path=database_path,
        alert_check_interval=alert_check_interval
    )
    
    # Initialize alert monitoring
    await bot.start_alert_monitoring()
    
    # Start Socket Mode handler
    await bot.start_socket_mode()


if __name__ == "__main__":
    asyncio.run(main())
