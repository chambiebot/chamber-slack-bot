"""Handler for /chamber-alert command.

Usage:
  /chamber-alert                            — Show current configuration
  /chamber-alert set <key> <value>          — Set a threshold value
  /chamber-alert enable <alert_type>        — Enable an alert type
  /chamber-alert disable <alert_type>       — Disable an alert type
  /chamber-alert history [type]             — Show recent alert history
  /chamber-alert channel add <#channel>     — Subscribe a channel to all alerts
  /chamber-alert channel remove <#channel>  — Unsubscribe a channel
"""

import logging
import re

from ..alerts.config import AlertConfig
from ..formatters import format_alert_config_message, format_error_message

logger = logging.getLogger(__name__)

VALID_SET_KEYS = [
    "idle_gpu_threshold_minutes",
    "idle_gpu_utilization_threshold",
    "cost_thresholds",
    "digest_schedule",
    "digest_time",
]

VALID_TOGGLE_TYPES = [
    "idle_gpu_alerts",
    "oom_alerts",
    "job_completion_alerts",
    "cost_alerts",
    "failure_alerts",
    "digest",
]

USAGE_TEXT = (
    "*Usage:*\n"
    "• `/chamber-alert` — Show config\n"
    "• `/chamber-alert set <key> <value>` — Set threshold\n"
    "• `/chamber-alert enable <type>` — Enable alert type\n"
    "• `/chamber-alert disable <type>` — Disable alert type\n"
    "• `/chamber-alert history [type]` — Recent alerts\n"
    "• `/chamber-alert channel add <#channel>` — Subscribe channel\n"
    "• `/chamber-alert channel remove <#channel>` — Unsubscribe channel"
)


async def handle_alerts(ack, respond, command, alert_config: AlertConfig):
    await ack()
    try:
        text = command.get("text", "").strip()

        if not text:
            config = await alert_config.get_config()
            await respond(blocks=format_alert_config_message(config))
            return

        parts = text.split()
        action = parts[0].lower()

        if action == "set" and len(parts) >= 3:
            await _handle_set(respond, alert_config, parts[1], " ".join(parts[2:]))

        elif action == "enable" and len(parts) >= 2:
            await _handle_toggle(respond, alert_config, parts[1], enable=True)

        elif action == "disable" and len(parts) >= 2:
            await _handle_toggle(respond, alert_config, parts[1], enable=False)

        elif action == "history":
            alert_type = parts[1] if len(parts) >= 2 else None
            await _handle_history(respond, alert_config, alert_type)

        elif action == "channel" and len(parts) >= 3:
            await _handle_channel(respond, alert_config, parts[1], parts[2])

        else:
            await respond(blocks=format_error_message(USAGE_TEXT))

    except Exception as e:
        logger.error("Error handling alerts command: %s", e, exc_info=True)
        await respond(blocks=format_error_message("Failed to update alert configuration."))


async def _handle_set(respond, alert_config: AlertConfig, key: str, value: str):
    if key not in VALID_SET_KEYS:
        await respond(
            blocks=format_error_message(
                f"Invalid key: `{key}`\nValid keys: {', '.join(f'`{k}`' for k in VALID_SET_KEYS)}"
            )
        )
        return
    await alert_config.set_config(key, value)
    await respond(text=f":white_check_mark: Updated `{key}` to `{value}`")
    logger.info("Alert config updated: %s = %s", key, value)


async def _handle_toggle(respond, alert_config: AlertConfig, alert_type: str, enable: bool):
    if alert_type not in VALID_TOGGLE_TYPES:
        await respond(
            blocks=format_error_message(
                f"Invalid type: `{alert_type}`\nValid types: {', '.join(f'`{t}`' for t in VALID_TOGGLE_TYPES)}"
            )
        )
        return
    config_key = f"{alert_type}_enabled"
    await alert_config.set_config(config_key, str(enable).lower())
    emoji = ":white_check_mark:" if enable else ":no_entry_sign:"
    word = "Enabled" if enable else "Disabled"
    await respond(text=f"{emoji} {word} `{alert_type}`")
    logger.info("Alert toggle: %s = %s", alert_type, enable)


async def _handle_history(respond, alert_config: AlertConfig, alert_type: str | None):
    if alert_type:
        alerts = await alert_config.get_alerts_by_type(alert_type, limit=10)
    else:
        alerts = await alert_config.get_recent_alerts(limit=10)

    if not alerts:
        await respond(text="_No recent alerts._")
        return

    lines = []
    for a in alerts:
        ack = " :white_check_mark:" if a.get("acknowledged") else ""
        lines.append(
            f"• `{a['alert_type']}` [{a['severity']}] {a['message']}{ack}\n  _{a['timestamp']}_"
        )

    await respond(
        blocks=[
            {"type": "header", "text": {"type": "plain_text", "text": "Recent Alerts", "emoji": True}},
            {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(lines)}},
        ]
    )


async def _handle_channel(respond, alert_config: AlertConfig, action: str, channel_ref: str):
    # Extract channel ID from Slack's <#C123|name> format
    match = re.match(r"<#(C[A-Z0-9]+)\|?([^>]*)>", channel_ref)
    if match:
        channel_id = match.group(1)
        channel_name = match.group(2) or channel_ref
    else:
        channel_id = channel_ref
        channel_name = channel_ref

    if action == "add":
        await alert_config.add_notification_channel(channel_id, channel_name, ["all"])
        await respond(text=f":white_check_mark: Subscribed <#{channel_id}> to all alerts")
        logger.info("Added notification channel: %s", channel_id)
    elif action == "remove":
        await alert_config.remove_notification_channel(channel_id)
        await respond(text=f":no_entry_sign: Unsubscribed <#{channel_id}> from alerts")
        logger.info("Removed notification channel: %s", channel_id)
    else:
        await respond(blocks=format_error_message("Use `channel add <#channel>` or `channel remove <#channel>`."))
