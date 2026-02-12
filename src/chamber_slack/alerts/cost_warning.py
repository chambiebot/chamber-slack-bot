"""Cost budget warning checker.

Monitors spend against budget and fires alerts when configured
thresholds (e.g. 80%, 90%, 100%) are breached.
"""

import logging
from datetime import datetime
from typing import List, Set

from ..chamber_client import Alert, ChamberClient

logger = logging.getLogger(__name__)


class CostWarningChecker:
    """Monitors cost against budget thresholds."""

    def __init__(self, chamber_client: ChamberClient):
        self.chamber_client = chamber_client
        self._fired_thresholds: Set[int] = set()

    async def check(self, config: dict) -> List[Alert]:
        """Check cost against budget thresholds.

        Args:
            config: Alert configuration dict with cost_thresholds key.

        Returns:
            List of Alert objects for newly-breached thresholds.
        """
        thresholds: List[int] = config.get("cost_thresholds", [80, 90, 100])
        alerts: List[Alert] = []

        metrics = await self.chamber_client.get_cost_metrics()
        pct = metrics.budget_used_percent
        now = datetime.now()

        for threshold in sorted(thresholds):
            if pct >= threshold and threshold not in self._fired_thresholds:
                severity = self._severity_for_threshold(threshold)
                alerts.append(
                    Alert(
                        alert_id=f"cost_{threshold}_{int(now.timestamp())}",
                        alert_type="cost_warning",
                        severity=severity,
                        message=f"Budget {pct:.1f}% used — {threshold}% threshold reached",
                        details={
                            "current_spend": metrics.current_spend,
                            "budget": metrics.budget,
                            "budget_percent": round(pct, 1),
                            "threshold": threshold,
                            "forecast_month_end": metrics.forecast_month_end,
                            "daily_spend": metrics.daily_spend,
                        },
                        timestamp=now,
                    )
                )
                self._fired_thresholds.add(threshold)
                logger.warning("Cost alert: %d%% threshold (actual %.1f%%)", threshold, pct)

        # If spend drops below the lowest threshold, reset to allow re-triggering
        if pct < min(thresholds, default=80):
            self._fired_thresholds.clear()

        return alerts

    @staticmethod
    def _severity_for_threshold(threshold: int) -> str:
        if threshold >= 100:
            return "critical"
        if threshold >= 90:
            return "warning"
        return "info"

    def reset(self):
        """Reset fired thresholds (useful for testing)."""
        self._fired_thresholds.clear()
