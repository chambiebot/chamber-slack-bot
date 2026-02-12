"""NVLink error alert checker.

Monitors for NVLink/interconnect errors between GPUs, which can indicate
hardware degradation and cause training performance drops or data corruption.
"""

import logging
from datetime import datetime
from typing import Dict, List, Set

from ..chamber_client import Alert, ChamberClient

logger = logging.getLogger(__name__)


class NVLinkErrorChecker:
    """Monitors for NVLink interconnect errors."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        self._seen_events: Set[str] = set()

    async def check(self, config: dict) -> List[Alert]:
        """Check for new NVLink error events.

        Args:
            config: Alert configuration dict.

        Returns:
            List of Alert objects for new NVLink errors.
        """
        error_threshold = config.get("nvlink_error_threshold", 100)
        alerts: List[Alert] = []
        events = await self.chamber_client.get_nvlink_errors(hours=1)
        now = datetime.now()

        for event in events:
            event_key = f"{event.get('node_id')}_{event.get('gpu_pair')}_{event.get('error_type', '')}"
            if event_key in self._seen_events:
                continue

            error_count = event.get("error_count", 0)
            if error_count < error_threshold:
                continue

            self._seen_events.add(event_key)
            node = event.get("node_id", "unknown")
            gpu_pair = event.get("gpu_pair", "unknown")
            cluster = event.get("cluster", "unknown")
            error_type = event.get("error_type", "unknown")

            severity = "critical" if error_count >= 10000 else "warning"

            alerts.append(
                Alert(
                    alert_id=f"nvlink_{node}_{gpu_pair}_{int(now.timestamp())}",
                    alert_type="nvlink_error",
                    severity=severity,
                    message=f"NVLink errors on {node} ({gpu_pair}): {error_count} {error_type} errors",
                    details={
                        "node_id": node,
                        "gpu_pair": gpu_pair,
                        "error_type": error_type,
                        "error_count": error_count,
                        "cluster": cluster,
                        "affected_job": event.get("affected_job", "N/A"),
                    },
                    timestamp=now,
                )
            )
            logger.warning(
                "NVLink error: %s on %s (%s) — %d errors",
                error_type, node, gpu_pair, error_count,
            )

        return alerts

    def reset(self):
        """Reset seen events (useful for testing)."""
        self._seen_events.clear()
