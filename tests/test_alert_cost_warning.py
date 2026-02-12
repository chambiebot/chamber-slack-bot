"""Tests for cost warning alert checker."""

from unittest.mock import AsyncMock

import pytest

from chamber_slack.alerts.cost_warning import CostWarningChecker
from chamber_slack.chamber_client import CostMetrics


def _metrics(pct=79.0, **kw):
    defaults = dict(
        current_spend=pct / 100 * 60_000,
        budget=60_000,
        budget_used_percent=pct,
        forecast_month_end=58_000,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=13_000,
        daily_spend=1_500,
        spend_trend="stable",
    )
    defaults.update(kw)
    return CostMetrics(**defaults)


@pytest.mark.asyncio
async def test_no_alert_below_threshold():
    client = AsyncMock()
    client.get_cost_metrics = AsyncMock(return_value=_metrics(pct=70))

    checker = CostWarningChecker(client)
    alerts = await checker.check({"cost_thresholds": [80, 90, 100]})
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_alert_at_80_percent():
    client = AsyncMock()
    client.get_cost_metrics = AsyncMock(return_value=_metrics(pct=82))

    checker = CostWarningChecker(client)
    alerts = await checker.check({"cost_thresholds": [80, 90, 100]})
    assert len(alerts) == 1
    assert alerts[0].severity == "info"
    assert "80%" in alerts[0].message


@pytest.mark.asyncio
async def test_alert_at_multiple_thresholds():
    client = AsyncMock()
    client.get_cost_metrics = AsyncMock(return_value=_metrics(pct=105))

    checker = CostWarningChecker(client)
    alerts = await checker.check({"cost_thresholds": [80, 90, 100]})
    # All three thresholds should fire at once
    assert len(alerts) == 3
    severities = {a.severity for a in alerts}
    assert "info" in severities
    assert "warning" in severities
    assert "critical" in severities


@pytest.mark.asyncio
async def test_no_duplicate_alerts():
    client = AsyncMock()
    client.get_cost_metrics = AsyncMock(return_value=_metrics(pct=85))

    checker = CostWarningChecker(client)
    alerts1 = await checker.check({"cost_thresholds": [80, 90, 100]})
    assert len(alerts1) == 1

    # Second check at same level should not re-alert
    alerts2 = await checker.check({"cost_thresholds": [80, 90, 100]})
    assert len(alerts2) == 0


@pytest.mark.asyncio
async def test_reset_on_drop_below_min_threshold():
    client = AsyncMock()
    checker = CostWarningChecker(client)

    # First: fire at 85%
    client.get_cost_metrics = AsyncMock(return_value=_metrics(pct=85))
    await checker.check({"cost_thresholds": [80, 90, 100]})
    assert len(checker._fired_thresholds) == 1

    # Drop below 80%
    client.get_cost_metrics = AsyncMock(return_value=_metrics(pct=75))
    await checker.check({"cost_thresholds": [80, 90, 100]})
    assert len(checker._fired_thresholds) == 0


@pytest.mark.asyncio
async def test_severity_mapping():
    assert CostWarningChecker._severity_for_threshold(80) == "info"
    assert CostWarningChecker._severity_for_threshold(90) == "warning"
    assert CostWarningChecker._severity_for_threshold(100) == "critical"
    assert CostWarningChecker._severity_for_threshold(110) == "critical"
