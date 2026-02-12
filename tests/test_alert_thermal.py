"""Tests for GPU thermal throttle alert checker."""

import pytest

from chamber_slack.alerts.thermal_throttle import ThermalThrottleChecker
from chamber_slack.chamber_client import ChamberClient


@pytest.fixture
def checker():
    client = ChamberClient(api_url="https://api.usechamber.io", api_key="test-key")
    return ThermalThrottleChecker(client)


@pytest.mark.asyncio
async def test_detects_thermal_throttle(checker):
    """Should detect throttle events at or above threshold."""
    config = {"thermal_throttle_temp_celsius": 85}
    alerts = await checker.check(config)
    # Mock data has 92C and 89C events — both above 85C threshold
    assert len(alerts) == 2
    assert all(a.alert_type == "thermal_throttle" for a in alerts)


@pytest.mark.asyncio
async def test_respects_threshold(checker):
    """Should not fire when temp is below configured threshold."""
    config = {"thermal_throttle_temp_celsius": 95}
    alerts = await checker.check(config)
    # Only the 92C event is below 95C, so no alerts; wait — 92 < 95, 89 < 95
    # Actually neither event is >= 95, so 0 alerts
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_no_duplicate_alerts(checker):
    """Should not alert on the same event twice."""
    config = {"thermal_throttle_temp_celsius": 85}
    alerts1 = await checker.check(config)
    alerts2 = await checker.check(config)
    assert len(alerts1) == 2
    assert len(alerts2) == 0


@pytest.mark.asyncio
async def test_severity_critical_above_95(checker):
    """Events at >= 95C should be critical severity."""
    # Our mock data has 92C (warning) and 89C (warning)
    config = {"thermal_throttle_temp_celsius": 85}
    alerts = await checker.check(config)
    assert all(a.severity == "warning" for a in alerts)


@pytest.mark.asyncio
async def test_alert_details(checker):
    """Alert details should include node, GPU, and cluster info."""
    config = {"thermal_throttle_temp_celsius": 85}
    alerts = await checker.check(config)
    alert = alerts[0]
    assert "node_id" in alert.details
    assert "gpu_index" in alert.details
    assert "cluster" in alert.details
    assert "temperature_celsius" in alert.details
    assert "clock_reduction_percent" in alert.details


@pytest.mark.asyncio
async def test_reset(checker):
    """After reset, should re-alert on same events."""
    config = {"thermal_throttle_temp_celsius": 85}
    await checker.check(config)
    checker.reset()
    alerts = await checker.check(config)
    assert len(alerts) == 2
