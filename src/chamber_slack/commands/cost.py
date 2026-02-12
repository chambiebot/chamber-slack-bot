"""Handler for /chamber-cost command."""

import logging
from slack_bolt.context.ack import Ack
from slack_bolt.context.respond import Respond

from ..chamber_client import ChamberClient
from ..formatters import format_cost_message, format_error_message

logger = logging.getLogger(__name__)


async def handle_cost(ack: Ack, respond: Respond, chamber_client: ChamberClient):
    """
    Handle /chamber-cost command.
    
    Shows current spend and forecast.
    """
    await ack()
    
    try:
        # Fetch cost metrics from Chamber API
        metrics = await chamber_client.get_cost_metrics()
        
        # Format as Slack blocks
        blocks = format_cost_message(metrics)
        
        # Send response
        await respond(blocks=blocks)
        
        logger.info("Sent cost response")
        
    except Exception as e:
        logger.error(f"Error handling cost command: {e}", exc_info=True)
        await respond(blocks=format_error_message(
            "Failed to fetch cost metrics. Please try again later."
        ))
