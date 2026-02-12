"""Handler for /chamber-cost command.

Usage:
  /chamber-cost              — Current spend overview
  /chamber-cost breakdown    — Cost breakdown by cluster and team
"""

import logging

from ..chamber_client import ChamberClient
from ..formatters import format_cost_breakdown_message, format_cost_message, format_error_message

logger = logging.getLogger(__name__)


async def handle_cost(ack, respond, command, chamber_client: ChamberClient):
    await ack()
    try:
        text = command.get("text", "").strip().lower()

        if text == "breakdown":
            breakdown = await chamber_client.get_cost_breakdown()
            blocks = format_cost_breakdown_message(breakdown)
        else:
            metrics = await chamber_client.get_cost_metrics()
            blocks = format_cost_message(metrics)

        await respond(blocks=blocks)
        logger.info("Sent cost response (mode=%s)", text or "overview")

    except Exception as e:
        logger.error("Error handling cost command: %s", e, exc_info=True)
        await respond(blocks=format_error_message("Failed to fetch cost metrics. Please try again later."))
