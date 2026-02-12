"""Handler for /chamber-alert command."""

import logging
from slack_bolt.context.ack import Ack
from slack_bolt.context.respond import Respond
from slack_bolt.context.say import Say

from ..alerts import AlertConfig
from ..formatters import format_alert_config_message, format_error_message

logger = logging.getLogger(__name__)


async def handle_alerts(
    ack: Ack,
    respond: Respond,
    command: dict,
    alert_config: AlertConfig
):
    """
    Handle /chamber-alert command.
    
    Configure alert thresholds and view current configuration.
    
    Usage:
      /chamber-alert                           - Show current config
      /chamber-alert set idle_threshold 45     - Set idle GPU threshold to 45 min
      /chamber-alert enable cost_alerts        - Enable cost alerts
      /chamber-alert disable job_complete      - Disable job completion alerts
    """
    await ack()
    
    try:
        text = command.get("text", "").strip()
        
        if not text:
            # Show current configuration
            config = await alert_config.get_config()
            blocks = format_alert_config_message(config)
            await respond(blocks=blocks)
            return
        
        # Parse command
        parts = text.split()
        action = parts[0].lower()
        
        if action == "set" and len(parts) >= 3:
            key = parts[1]
            value = " ".join(parts[2:])
            
            # Validate and set config
            valid_keys = [
                "idle_gpu_threshold_minutes",
                "idle_gpu_utilization_threshold",
                "digest_schedule",
                "digest_time"
            ]
            
            if key not in valid_keys:
                await respond(blocks=format_error_message(
                    f"Invalid config key: {key}. Valid keys: {', '.join(valid_keys)}"
                ))
                return
            
            await alert_config.set_config(key, value)
            await respond(text=f"✅ Updated `{key}` to `{value}`")
            logger.info(f"Updated alert config: {key} = {value}")
        
        elif action == "enable" and len(parts) >= 2:
            setting = parts[1]
            await alert_config.set_config(f"{setting}_enabled", "true")
            await respond(text=f"✅ Enabled `{setting}` alerts")
            logger.info(f"Enabled alert: {setting}")
        
        elif action == "disable" and len(parts) >= 2:
            setting = parts[1]
            await alert_config.set_config(f"{setting}_enabled", "false")
            await respond(text=f"❌ Disabled `{setting}` alerts")
            logger.info(f"Disabled alert: {setting}")
        
        else:
            await respond(blocks=format_error_message(
                "Invalid command. Usage:\n"
                "• `/chamber-alert` - Show config\n"
                "• `/chamber-alert set <key> <value>`\n"
                "• `/chamber-alert enable <alert_type>`\n"
                "• `/chamber-alert disable <alert_type>`"
            ))
    
    except Exception as e:
        logger.error(f"Error handling alerts command: {e}", exc_info=True)
        await respond(blocks=format_error_message(
            "Failed to update alert configuration. Please try again later."
        ))
