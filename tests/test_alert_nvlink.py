"""Tests for NVLink error alert checker."""

import pytest

from chamber_slack.alerts.nvlink_errors import NVLinkErrorChecker
from chamber_slack.chamber_client import ChamberClient


@pytest.fixture
def checker():
    client = ChamberClient(api_url="https://api.usechamber.io", api_key="test-key")
    return NVLinkErrorChecker(client)


@pytest.mark.asyncio
async def test_detects_nvlink_errors(checker):
    """Should detect NVLink errors above threshold."""
    config = {"nvlink_error_threshold": 100}
    alerts = await checker.check(config)
    # Mock data has 1247 errors — above 100 threshold
    assert len(alerts) == 1
    assert alerts[0].alert_type == "nvlink_error"


@pytest.mark.asyncio
async def test_respects_threshold(checker):
    """Should not fire when error count is below threshold."""
    config = {"nvlink_error_threshold": 5000}
    alerts = await checker.check(config)
    # 1247 < 5000 — no alerts
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_no_duplicate_alerts(checker):
    """Should not alert on the same event twice."""
    config = {"nvlink_error_threshold": 100}
    alerts1 = await checker.check(config)
    alerts2 = await checker.check(config)
    assert len(alerts1) == 1
    assert len(alerts2) == 0


@pytest.mark.asyncio
async def test_severity_warning_below_10k(checker):
    """Events with < 10000 errors should be warning severity."""
    config = {"nvlink_error_threshold": 100}
    alerts = await checker.check(config)
    assert alerts[0].severity == "warning"


@pytest.mark.asyncio
async def test_alert_details(checker):
    """Alert details should include node, GPU pair, and error info."""
    config = {"nvlink_error_threshold": 100}
    alerts = await checker.check(config)
    details = alerts[0].details
    assert "node_id" in details
    assert "gpu_pair" in details
    assert "error_type" in details
    assert "error_count" in details
    assert "cluster" in details


@pytest.mark.asyncio
async def test_reset(checker):
    """After reset, should re-alert on same events."""
    config = {"nvlink_error_threshold": 100}
    await checker.check(config)
    checker.reset()
    alerts = await checker.check(config)
    assert len(alerts) == 1
