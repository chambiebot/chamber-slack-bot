"""Tests for alert configuration."""

import pytest
import tempfile
import os

from chamber_slack.alerts import AlertConfig


@pytest.fixture
async def alert_config():
    """Create a temporary alert config for testing."""
    # Create temporary database
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    
    config = AlertConfig(path)
    await config.initialize()
    
    yield config
    
    # Cleanup
    os.unlink(path)


@pytest.mark.asyncio
async def test_get_default_config(alert_config):
    """Test getting default configuration."""
    config = await alert_config.get_config()
    
    assert isinstance(config, dict)
    assert config["idle_gpu_alerts_enabled"] is True
    assert config["idle_gpu_threshold_minutes"] == 30
    assert config["job_completion_alerts_enabled"] is True


@pytest.mark.asyncio
async def test_set_config(alert_config):
    """Test setting configuration values."""
    await alert_config.set_config("idle_gpu_threshold_minutes", "45")
    
    config = await alert_config.get_config()
    assert config["idle_gpu_threshold_minutes"] == 45


@pytest.mark.asyncio
async def test_log_alert(alert_config):
    """Test logging alerts."""
    await alert_config.log_alert(
        alert_id="test_001",
        alert_type="idle_gpu",
        severity="warning",
        message="Test alert",
        details={"cluster": "test"}
    )
    
    alerts = await alert_config.get_recent_alerts(limit=10)
    assert len(alerts) == 1
    assert alerts[0]["alert_id"] == "test_001"


@pytest.mark.asyncio
async def test_notification_channels(alert_config):
    """Test notification channel management."""
    await alert_config.add_notification_channel(
        channel_id="C12345",
        channel_name="gpu-alerts",
        alert_types=["idle_gpu", "cost_warning"]
    )
    
    channels = await alert_config.get_notification_channels()
    assert "C12345" in channels
    assert "idle_gpu" in channels["C12345"]
