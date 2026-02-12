"""Handler for /chamber-status command.

Usage:
  /chamber-status           — Quick cluster overview
  /chamber-status detail    — Detailed view with health info
  /chamber-status <cluster> — Single cluster detail
"""

import logging

from ..chamber_client import ChamberClient
from ..formatters import format_error_message, format_status_detail_message, format_status_message

logger = logging.getLogger(__name__)


async def handle_status(ack, respond, command, chamber_client: ChamberClient):
    await ack()
    try:
        text = command.get("text", "").strip().lower()
        clusters = await chamber_client.get_cluster_status()

        if text == "detail":
            health = await chamber_client.get_cluster_health()
            blocks = format_status_detail_message(clusters, health)
        elif text:
            # Filter to a specific cluster
            matched = [c for c in clusters if text in c.cluster_name.lower()]
            if not matched:
                await respond(
                    blocks=format_error_message(
                        f"No cluster matching '{text}'. Available: {', '.join(c.cluster_name for c in clusters)}"
                    )
                )
                return
            blocks = format_status_message(matched)
        else:
            blocks = format_status_message(clusters)

        await respond(blocks=blocks)
        logger.info("Sent status response (mode=%s)", text or "overview")

    except Exception as e:
        logger.error("Error handling status command: %s", e, exc_info=True)
        await respond(blocks=format_error_message("Failed to fetch cluster status. Please try again later."))
