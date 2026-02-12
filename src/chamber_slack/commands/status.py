"""Handler for /chamber-status command."""

import logging
from slack_bolt.context.ack import Ack
from slack_bolt.context.respond import Respond

from ..chamber_client import ChamberClient
from ..formatters import format_status_message, format_error_message

logger = logging.getLogger(__name__)


async def handle_status(ack: Ack, respond: Respond, chamber_client: ChamberClient):
    """
    Handle /chamber-status command.
    
    Shows cluster GPU utilization summary.
    """
    await ack()
    
    try:
        # Fetch cluster status from Chamber API
        clusters = await chamber_client.get_cluster_status()
        
        # Format as Slack blocks
        blocks = format_status_message(clusters)
        
        # Send response
        await respond(blocks=blocks)
        
        logger.info("Sent status response")
        
    except Exception as e:
        logger.error(f"Error handling status command: {e}", exc_info=True)
        await respond(blocks=format_error_message(
            "Failed to fetch cluster status. Please try again later."
        ))
