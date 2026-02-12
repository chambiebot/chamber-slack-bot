"""Handler for /chamber-jobs command."""

import logging
from slack_bolt.context.ack import Ack
from slack_bolt.context.respond import Respond

from ..chamber_client import ChamberClient
from ..formatters import format_jobs_message, format_error_message

logger = logging.getLogger(__name__)


async def handle_jobs(ack: Ack, respond: Respond, chamber_client: ChamberClient):
    """
    Handle /chamber-jobs command.
    
    Shows active training jobs with progress.
    """
    await ack()
    
    try:
        # Fetch active jobs from Chamber API
        jobs = await chamber_client.get_active_jobs()
        
        # Format as Slack blocks
        blocks = format_jobs_message(jobs)
        
        # Send response
        await respond(blocks=blocks)
        
        logger.info(f"Sent jobs response ({len(jobs)} active jobs)")
        
    except Exception as e:
        logger.error(f"Error handling jobs command: {e}", exc_info=True)
        await respond(blocks=format_error_message(
            "Failed to fetch active jobs. Please try again later."
        ))
