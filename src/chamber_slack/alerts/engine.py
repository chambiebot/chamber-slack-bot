"""Alert engine — orchestrates all alert checkers on a schedule."""

import asyncio
import logging
from typing import List, Optional

from ..chamber_client import Alert, ChamberClient
from .config import AlertConfig
from .cost_warning import CostWarningChecker
from .daily_digest import DailyDigestGenerator
from .gpu_idle import GPUIdleChecker
from .job_completion import JobCompletionChecker
from .nvlink_errors import NVLinkErrorChecker
from .oom import OOMChecker
from .thermal_throttle import ThermalThrottleChecker
from .training_stalled import TrainingStalledChecker

logger = logging.getLogger(__name__)


class AlertEngine:
    """Runs all alert checkers on a periodic schedule and logs results."""

    def __init__(self, chamber_client: ChamberClient, alert_config: AlertConfig):
        self.chamber_client = chamber_client
        self.alert_config = alert_config

        # Individual checkers
        self.gpu_idle_checker = GPUIdleChecker(chamber_client)
        self.oom_checker = OOMChecker(chamber_client)
        self.job_checker = JobCompletionChecker(chamber_client)
        self.cost_checker = CostWarningChecker(chamber_client)
        self.thermal_checker = ThermalThrottleChecker(chamber_client)
        self.nvlink_checker = NVLinkErrorChecker(chamber_client)
        self.stalled_checker = TrainingStalledChecker(chamber_client)
        self.digest_generator = DailyDigestGenerator(chamber_client)

        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self, check_interval_seconds: int = 300):
        """Start the periodic monitoring loop."""
        if self._running:
            logger.warning("Alert engine already running")
            return
        self._running = True
        self._task = asyncio.create_task(self._loop(check_interval_seconds))
        logger.info("Alert engine started (interval=%ds)", check_interval_seconds)

    async def stop(self):
        """Gracefully stop the monitoring loop."""
        if not self._running:
            return
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Alert engine stopped")

    async def check_now(self) -> List[Alert]:
        """Run all checkers immediately and return alerts."""
        return await self._run_checks()

    # ------------------------------------------------------------------

    async def _loop(self, interval: int):
        while self._running:
            try:
                await self._run_checks()
            except Exception:
                logger.exception("Error in alert monitoring cycle")
            await asyncio.sleep(interval)

    async def _run_checks(self) -> List[Alert]:
        config = await self.alert_config.get_config()
        alerts: List[Alert] = []

        if config.get("idle_gpu_alerts_enabled", True):
            alerts.extend(await self.gpu_idle_checker.check(config))

        if config.get("oom_alerts_enabled", True):
            alerts.extend(await self.oom_checker.check(config))

        if config.get("job_completion_alerts_enabled", True):
            alerts.extend(await self.job_checker.check(config))

        if config.get("cost_alerts_enabled", True):
            alerts.extend(await self.cost_checker.check(config))

        if config.get("thermal_throttle_alerts_enabled", True):
            alerts.extend(await self.thermal_checker.check(config))

        if config.get("nvlink_error_alerts_enabled", True):
            alerts.extend(await self.nvlink_checker.check(config))

        if config.get("training_stalled_alerts_enabled", True):
            alerts.extend(await self.stalled_checker.check(config))

        # Log every alert to the database
        for alert in alerts:
            await self.alert_config.log_alert(
                alert.alert_id,
                alert.alert_type,
                alert.severity,
                alert.message,
                alert.details,
            )

        if alerts:
            logger.info("Alert cycle produced %d alert(s)", len(alerts))

        return alerts
