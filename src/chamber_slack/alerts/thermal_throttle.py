"""GPU thermal throttle alert checker.

Monitors for GPUs hitting thermal limits and throttling clock speeds,
which degrades training performance silently.
"""

import logging
from datetime import datetime
from typing import Dict, List, Set

from ..chamber_client import Alert, ChamberClient

logger = logging.getLogger(__name__)


class ThermalThrottleChecker:
    """Monitors for GPU thermal throttling events."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        self._seen_events: Set[str] = set()

    async def check(self, config: dict) -> List[Alert]:
        """Check for new thermal throttle events.

        Args:
            config: Alert configuration dict.

        Returns:
            List of Alert objects for new throttle events.
        """
        temp_threshold = config.get("thermal_throttle_temp_celsius", 85)
        alerts: List[Alert] = []
        events = await self.chamber_client.get_thermal_events(hours=1)
        now = datetime.now()

        for event in events:
            event_key = f"{event.get('node_id')}_{event.get('gpu_index')}_{event.get('throttle_reason', '')}"
            if event_key in self._seen_events:
                continue

            temp = event.get("temperature_celsius", 0)
            if temp < temp_threshold:
                continue

            self._seen_events.add(event_key)
            node = event.get("node_id", "unknown")
            cluster = event.get("cluster", "unknown")
            gpu_idx = event.get("gpu_index", "?")
            reduction = event.get("clock_reduction_percent", 0)
            reason = event.get("throttle_reason", "unknown")

            severity = "critical" if temp >= 95 else "warning"

            alerts.append(
                Alert(
                    alert_id=f"thermal_{node}_gpu{gpu_idx}_{int(now.timestamp())}",
                    alert_type="thermal_throttle",
                    severity=severity,
                    message=f"GPU{gpu_idx} on {node} throttled at {temp}C (-{reduction}% clock)",
                    details={
                        "node_id": node,
                        "gpu_index": gpu_idx,
                        "gpu_type": event.get("gpu_type", "unknown"),
                        "temperature_celsius": temp,
                        "throttle_reason": reason,
                        "clock_reduction_percent": reduction,
                        "cluster": cluster,
                        "affected_job": event.get("affected_job", "N/A"),
                    },
                    timestamp=now,
                )
            )
            logger.warning(
                "Thermal throttle: GPU%s on %s at %dC (%s)",
                gpu_idx, node, temp, reason,
            )

        return alerts

    def reset(self):
        """Reset seen events (useful for testing)."""
        self._seen_events.clear()
