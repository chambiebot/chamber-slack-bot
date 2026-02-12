"""Handler for /chamber-jobs command.

Usage:
  /chamber-jobs                 — List active (running + pending) jobs
  /chamber-jobs all             — List all recent jobs (incl. completed/failed)
  /chamber-jobs <job_id>        — Show details for a single job
  /chamber-jobs user <name>     — Filter by user/team
  /chamber-jobs cluster <name>  — Filter by cluster
"""

import logging

from ..chamber_client import ChamberClient
from ..formatters import format_error_message, format_jobs_detail_message, format_jobs_message

logger = logging.getLogger(__name__)


async def handle_jobs(ack, respond, command, chamber_client: ChamberClient):
    await ack()
    try:
        text = command.get("text", "").strip()
        parts = text.split() if text else []

        if not parts:
            jobs = await chamber_client.get_active_jobs()
            blocks = format_jobs_message(jobs)
        elif parts[0].lower() == "all":
            jobs = await chamber_client.get_all_jobs()
            blocks = format_jobs_message(jobs)
        elif parts[0].lower() == "user" and len(parts) >= 2:
            user = parts[1]
            jobs = await chamber_client.get_jobs_by_user(user)
            if not jobs:
                await respond(blocks=format_error_message(f"No jobs found for user '{user}'."))
                return
            blocks = format_jobs_message(jobs)
        elif parts[0].lower() == "cluster" and len(parts) >= 2:
            cluster = parts[1]
            jobs = await chamber_client.get_jobs_by_cluster(cluster)
            if not jobs:
                await respond(blocks=format_error_message(f"No jobs found on cluster '{cluster}'."))
                return
            blocks = format_jobs_message(jobs)
        else:
            # Treat as job_id lookup
            job_id = parts[0]
            job = await chamber_client.get_job_details(job_id)
            if not job:
                await respond(blocks=format_error_message(f"Job '{job_id}' not found."))
                return
            blocks = format_jobs_detail_message(job)

        await respond(blocks=blocks)
        logger.info("Sent jobs response")

    except Exception as e:
        logger.error("Error handling jobs command: %s", e, exc_info=True)
        await respond(blocks=format_error_message("Failed to fetch jobs. Please try again later."))
