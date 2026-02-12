"""GPU idle alert checker.

Detects GPUs that are allocated but underutilized beyond a configured
threshold duration.
"""

import logging
from datetime import datetime
from typing import Dict, List

from ..chamber_client import Alert, ChamberClient

logger = logging.getLogger(__name__)


class GPUIdleChecker:
    """Monitors GPU idle conditions across clusters."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        # cluster_name -> {"first_seen": datetime, "idle_count": int}
        self._idle_state: Dict[str, Dict] = {}

    async def check(self, config: dict) -> List[Alert]:
        """Check for idle GPU conditions.

        Args:
            config: Alert configuration dict with idle_gpu_* keys.

        Returns:
            List of Alert objects for clusters exceeding the idle threshold.
        """
        threshold_minutes = config.get("idle_gpu_threshold_minutes", 30)
        alerts: List[Alert] = []

        clusters = await self.chamber_client.get_cluster_status()
        now = datetime.now()

        for cluster in clusters:
            name = cluster.cluster_name
            if cluster.idle_gpus > 0:
                if name not in self._idle_state:
                    self._idle_state[name] = {
                        "first_seen": now,
                        "idle_count": cluster.idle_gpus,
                    }

                state = self._idle_state[name]
                duration_min = (now - state["first_seen"]).total_seconds() / 60

                if duration_min >= threshold_minutes:
                    alerts.append(
                        Alert(
                            alert_id=f"idle_gpu_{name}_{int(now.timestamp())}",
                            alert_type="idle_gpu",
                            severity="warning",
                            message=f"{cluster.idle_gpus} GPUs idle in {name} for {int(duration_min)}m",
                            details={
                                "cluster": name,
                                "idle_gpus": cluster.idle_gpus,
                                "duration_minutes": int(duration_min),
                                "gpu_type": cluster.gpu_type,
                                "total_gpus": cluster.total_gpus,
                            },
                            timestamp=now,
                        )
                    )
                    logger.info(
                        "Idle GPU alert: %d idle in %s for %dm",
                        cluster.idle_gpus,
                        name,
                        int(duration_min),
                    )
            else:
                # No longer idle — clear state
                self._idle_state.pop(name, None)

        return alerts

    def reset(self):
        """Reset tracked idle state (useful for testing)."""
        self._idle_state.clear()
