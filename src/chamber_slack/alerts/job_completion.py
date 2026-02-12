"""Job completion and failure alert checker.

Tracks job statuses across check cycles and fires alerts when jobs
transition to completed, failed, or oom_killed.
"""

import logging
from datetime import datetime
from typing import Dict, List

from ..chamber_client import Alert, ChamberClient, Job

logger = logging.getLogger(__name__)


class JobCompletionChecker:
    """Monitors job status transitions."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        # job_id -> last known status
        self._last_states: Dict[str, str] = {}

    async def check(self, config: dict) -> List[Alert]:
        """Check for job completions and failures.

        Args:
            config: Alert configuration dict.

        Returns:
            List of Alert objects for status transitions.
        """
        alerts: List[Alert] = []
        jobs = await self.chamber_client.get_all_jobs()
        now = datetime.now()

        for job in jobs:
            prev = self._last_states.get(job.job_id)
            current = job.status

            if prev is not None and prev != current:
                alert = self._build_transition_alert(job, prev, current, now)
                if alert:
                    alerts.append(alert)

            self._last_states[job.job_id] = current

        return alerts

    def _build_transition_alert(
        self, job: Job, prev: str, current: str, now: datetime
    ) -> Alert | None:
        if current == "completed":
            return Alert(
                alert_id=f"job_complete_{job.job_id}_{int(now.timestamp())}",
                alert_type="job_complete",
                severity="info",
                message=f"Job '{job.name}' completed successfully",
                details={
                    "job_id": job.job_id,
                    "job_name": job.name,
                    "gpus_used": job.gpus_allocated,
                    "gpu_type": job.gpu_type,
                    "user": job.user,
                    "cluster": job.cluster,
                    "previous_status": prev,
                },
                timestamp=now,
            )
        elif current == "failed":
            return Alert(
                alert_id=f"job_failed_{job.job_id}_{int(now.timestamp())}",
                alert_type="failure",
                severity="critical",
                message=f"Job '{job.name}' failed (exit code: {job.exit_code})",
                details={
                    "job_id": job.job_id,
                    "job_name": job.name,
                    "gpus_allocated": job.gpus_allocated,
                    "user": job.user,
                    "cluster": job.cluster,
                    "exit_code": job.exit_code,
                    "error": job.error_message or "Check logs for details",
                },
                timestamp=now,
            )
        elif current == "oom_killed":
            return Alert(
                alert_id=f"job_oom_{job.job_id}_{int(now.timestamp())}",
                alert_type="oom",
                severity="critical",
                message=f"Job '{job.name}' killed by OOM",
                details={
                    "job_id": job.job_id,
                    "job_name": job.name,
                    "gpus_allocated": job.gpus_allocated,
                    "user": job.user,
                    "cluster": job.cluster,
                    "error": job.error_message or "OOMKilled",
                    "peak_gpu_memory_percent": job.peak_gpu_memory_percent,
                },
                timestamp=now,
            )
        return None

    def reset(self):
        """Reset state tracking (useful for testing)."""
        self._last_states.clear()
