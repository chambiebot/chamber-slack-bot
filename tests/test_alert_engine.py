"""Tests for the alert engine orchestrator."""

import os
import tempfile

import pytest
import pytest_asyncio

from chamber_slack.alerts.config import AlertConfig
from chamber_slack.alerts.engine import AlertEngine
from chamber_slack.chamber_client import ChamberClient


@pytest_asyncio.fixture
async def engine():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    client = ChamberClient("https://api.usechamber.io", "test-key")
    config = AlertConfig(path)
    await config.initialize()

    eng = AlertEngine(client, config)
    yield eng

    os.unlink(path)


@pytest.mark.asyncio
async def test_check_now_returns_list(engine):
    alerts = await engine.check_now()
    assert isinstance(alerts, list)


@pytest.mark.asyncio
async def test_check_now_logs_alerts(engine):
    # Run a check cycle — the mock client may or may not produce alerts
    # but the engine should not crash
    alerts = await engine.check_now()

    # If any alerts were produced, they should be in history
    if alerts:
        recent = await engine.alert_config.get_recent_alerts(limit=50)
        alert_ids = {a["alert_id"] for a in recent}
        for alert in alerts:
            assert alert.alert_id in alert_ids


@pytest.mark.asyncio
async def test_engine_respects_disabled_checks(engine):
    # Disable all alert types
    await engine.alert_config.set_config("idle_gpu_alerts_enabled", "false")
    await engine.alert_config.set_config("oom_alerts_enabled", "false")
    await engine.alert_config.set_config("job_completion_alerts_enabled", "false")
    await engine.alert_config.set_config("cost_alerts_enabled", "false")
    await engine.alert_config.set_config("thermal_throttle_alerts_enabled", "false")
    await engine.alert_config.set_config("nvlink_error_alerts_enabled", "false")
    await engine.alert_config.set_config("training_stalled_alerts_enabled", "false")

    alerts = await engine.check_now()
    assert alerts == []


@pytest.mark.asyncio
async def test_start_and_stop(engine):
    await engine.start(check_interval_seconds=9999)
    assert engine._running is True
    await engine.stop()
    assert engine._running is False


@pytest.mark.asyncio
async def test_stop_when_not_running(engine):
    # Should not raise
    await engine.stop()
    assert engine._running is False
