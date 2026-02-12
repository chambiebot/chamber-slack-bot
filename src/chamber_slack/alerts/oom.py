"""OOM (Out of Memory) alert checker.

Polls the Chamber API for recent OOM kill events and generates alerts
for ones not yet seen.
"""

import logging
from datetime import datetime
from typing import Dict, List, Set

from ..chamber_client import Alert, ChamberClient

logger = logging.getLogger(__name__)


class OOMChecker:
    """Monitors for GPU out-of-memory events."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        self._seen_events: Set[str] = set()

    async def check(self, config: dict) -> List[Alert]:
        """Check for new OOM events.

        Args:
            config: Alert configuration dict.

        Returns:
            List of Alert objects for new OOM events.
        """
        alerts: List[Alert] = []
        events = await self.chamber_client.get_oom_events(hours=1)
        now = datetime.now()

        for event in events:
            event_key = f"{event.get('job_id')}_{event.get('timestamp', '')}"
            if event_key in self._seen_events:
                continue

            self._seen_events.add(event_key)
            job_name = event.get("job_name", "unknown")
            cluster = event.get("cluster", "unknown")
            peak = event.get("peak_memory_gb", "?")
            available = event.get("gpu_memory_available_gb", "?")

            alerts.append(
                Alert(
                    alert_id=f"oom_{event.get('job_id', 'unknown')}_{int(now.timestamp())}",
                    alert_type="oom",
                    severity="critical",
                    message=f"OOM kill: {job_name} on {cluster} (peak {peak}GB / {available}GB)",
                    details={
                        "job_id": event.get("job_id", "N/A"),
                        "job_name": job_name,
                        "cluster": cluster,
                        "node": event.get("node", "N/A"),
                        "peak_memory_gb": peak,
                        "available_memory_gb": available,
                        "user": event.get("user", "N/A"),
                    },
                    timestamp=now,
                )
            )
            logger.warning("OOM alert: %s on %s", job_name, cluster)

        return alerts

    def reset(self):
        """Reset seen events (useful for testing)."""
        self._seen_events.clear()
