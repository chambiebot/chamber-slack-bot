"""Tests for alert configuration management."""

import pytest


@pytest.mark.asyncio
async def test_get_default_config(alert_config):
    config = await alert_config.get_config()
    assert isinstance(config, dict)
    assert config["idle_gpu_alerts_enabled"] is True
    assert config["idle_gpu_threshold_minutes"] == 30
    assert config["oom_alerts_enabled"] is True
    assert config["job_completion_alerts_enabled"] is True
    assert config["cost_alerts_enabled"] is True
    assert config["digest_enabled"] is True
    assert config["digest_time"] == "09:00"


@pytest.mark.asyncio
async def test_set_and_get_config(alert_config):
    await alert_config.set_config("idle_gpu_threshold_minutes", "45")
    config = await alert_config.get_config()
    assert config["idle_gpu_threshold_minutes"] == 45


@pytest.mark.asyncio
async def test_set_config_boolean(alert_config):
    await alert_config.set_config("idle_gpu_alerts_enabled", "false")
    config = await alert_config.get_config()
    assert config["idle_gpu_alerts_enabled"] is False


@pytest.mark.asyncio
async def test_get_value(alert_config):
    val = await alert_config.get_value("idle_gpu_threshold_minutes")
    assert val == 30

    missing = await alert_config.get_value("nonexistent", default="fallback")
    assert missing == "fallback"


@pytest.mark.asyncio
async def test_log_and_get_alerts(alert_config):
    await alert_config.log_alert(
        alert_id="test_001",
        alert_type="idle_gpu",
        severity="warning",
        message="Test alert",
        details={"cluster": "test"},
    )
    await alert_config.log_alert(
        alert_id="test_002",
        alert_type="oom",
        severity="critical",
        message="OOM alert",
        details={"job": "j1"},
    )

    all_alerts = await alert_config.get_recent_alerts(limit=10)
    assert len(all_alerts) == 2

    idle_alerts = await alert_config.get_alerts_by_type("idle_gpu")
    assert len(idle_alerts) == 1
    assert idle_alerts[0]["alert_id"] == "test_001"


@pytest.mark.asyncio
async def test_acknowledge_alert(alert_config):
    await alert_config.log_alert("ack_test", "idle_gpu", "warning", "msg")
    await alert_config.acknowledge_alert("ack_test")

    alerts = await alert_config.get_recent_alerts()
    assert alerts[0]["acknowledged"] == 1


@pytest.mark.asyncio
async def test_notification_channels(alert_config):
    await alert_config.add_notification_channel("C111", "gpu-alerts", ["idle_gpu", "oom"])
    await alert_config.add_notification_channel("C222", "cost-alerts", ["cost_warning"])

    channels = await alert_config.get_notification_channels()
    assert "C111" in channels
    assert "idle_gpu" in channels["C111"]
    assert "C222" in channels
    assert "cost_warning" in channels["C222"]


@pytest.mark.asyncio
async def test_remove_notification_channel(alert_config):
    await alert_config.add_notification_channel("C333", "temp", ["all"])
    await alert_config.remove_notification_channel("C333")
    channels = await alert_config.get_notification_channels()
    assert "C333" not in channels


@pytest.mark.asyncio
async def test_update_notification_channel(alert_config):
    await alert_config.add_notification_channel("C444", "chan", ["idle_gpu"])
    await alert_config.add_notification_channel("C444", "chan", ["idle_gpu", "oom"])
    channels = await alert_config.get_notification_channels()
    assert "oom" in channels["C444"]
