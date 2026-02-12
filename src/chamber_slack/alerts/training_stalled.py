"""Training stalled alert checker.

Detects training jobs that have stopped making progress — loss plateau,
zero steps/min, or stale log updates — burning GPU hours without useful work.
"""

import logging
from datetime import datetime
from typing import Dict, List, Set

from ..chamber_client import Alert, ChamberClient

logger = logging.getLogger(__name__)


class TrainingStalledChecker:
    """Monitors for training jobs that have stalled."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        self._alerted_jobs: Set[str] = set()

    async def check(self, config: dict) -> List[Alert]:
        """Check for stalled training jobs.

        A job is considered stalled if:
        - steps_per_minute == 0 (no forward progress)
        - OR last_log_update is older than stall_threshold_minutes
        - OR loss has not changed across the last N readings (loss plateau)

        Args:
            config: Alert configuration dict.

        Returns:
            List of Alert objects for stalled jobs.
        """
        stall_minutes = config.get("training_stall_threshold_minutes", 30)
        alerts: List[Alert] = []
        metrics = await self.chamber_client.get_training_metrics()
        now = datetime.now()

        for m in metrics:
            job_id = m.get("job_id", "unknown")
            if job_id in self._alerted_jobs:
                continue

            reasons = []

            # Check zero throughput
            if m.get("steps_per_minute", 0) == 0:
                reasons.append("zero throughput (0 steps/min)")

            # Check stale log updates
            last_log = m.get("last_log_update")
            if last_log:
                try:
                    last_dt = datetime.fromisoformat(last_log)
                    stale_min = (now - last_dt).total_seconds() / 60
                    if stale_min >= stall_minutes:
                        reasons.append(f"no log updates for {int(stale_min)}m")
                except (ValueError, TypeError):
                    pass

            # Check loss plateau
            loss_history = m.get("loss_history", [])
            if len(loss_history) >= 5:
                unique_values = set(loss_history[-5:])
                if len(unique_values) == 1:
                    reasons.append(f"loss plateau at {loss_history[-1]}")

            if not reasons:
                continue

            self._alerted_jobs.add(job_id)
            job_name = m.get("job_name", "unknown")
            cluster = m.get("cluster", "unknown")
            gpus = m.get("gpus_allocated", 0)
            reason_str = "; ".join(reasons)

            alerts.append(
                Alert(
                    alert_id=f"stalled_{job_id}_{int(now.timestamp())}",
                    alert_type="training_stalled",
                    severity="warning",
                    message=f"Training stalled: {job_name} ({reason_str})",
                    details={
                        "job_id": job_id,
                        "job_name": job_name,
                        "cluster": cluster,
                        "user": m.get("user", "N/A"),
                        "gpus_allocated": gpus,
                        "steps_per_minute": m.get("steps_per_minute", 0),
                        "steps_completed": m.get("steps_completed", 0),
                        "steps_total": m.get("steps_total", 0),
                        "current_loss": m.get("loss"),
                        "stall_reasons": reason_str,
                    },
                    timestamp=now,
                )
            )
            logger.warning("Training stalled: %s — %s", job_name, reason_str)

        return alerts

    def reset(self):
        """Reset alerted jobs (useful for testing)."""
        self._alerted_jobs.clear()
