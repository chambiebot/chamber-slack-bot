"""Daily digest generator.

Collects cluster utilization, job summary, cost metrics, and OOM events
and formats them into a single daily summary message.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List

from ..chamber_client import ChamberClient
from ..formatters import format_daily_digest

logger = logging.getLogger(__name__)


class DailyDigestGenerator:
    """Generates the daily infrastructure digest."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        self._last_digest_date: str | None = None

    async def should_send(self, config: dict) -> bool:
        """Check if digest should be sent now based on config.

        Returns True at most once per day, when the current time is
        at or past the configured digest_time and no digest has been
        sent today yet.
        """
        if not config.get("digest_enabled", True):
            return False

        digest_time_str = config.get("digest_time", "09:00")
        try:
            hour, minute = map(int, digest_time_str.split(":"))
        except (ValueError, AttributeError):
            hour, minute = 9, 0

        now = datetime.now()
        today = now.strftime("%Y-%m-%d")

        if self._last_digest_date == today:
            return False

        if now.hour > hour or (now.hour == hour and now.minute >= minute):
            return True

        return False

    async def generate(self) -> List[Dict[str, Any]]:
        """Generate the daily digest blocks.

        Returns:
            Slack Block Kit blocks for the digest message.
        """
        clusters = await self.chamber_client.get_cluster_status()
        jobs = await self.chamber_client.get_all_jobs()
        cost = await self.chamber_client.get_cost_metrics()
        oom_events = await self.chamber_client.get_oom_events(hours=24)

        self._last_digest_date = datetime.now().strftime("%Y-%m-%d")
        logger.info("Generated daily digest")

        return format_daily_digest(clusters, jobs, cost, oom_events)

    def reset(self):
        """Reset last digest date (useful for testing)."""
        self._last_digest_date = None
