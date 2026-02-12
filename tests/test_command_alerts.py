"""Tests for /chamber-alert command handler."""

import pytest

from chamber_slack.commands.alerts import handle_alerts


@pytest.mark.asyncio
async def test_alert_show_config(mock_ack, mock_respond, alert_config):
    command = {"text": ""}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    assert len(mock_ack.calls) == 1
    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "Configuration" in text or "Enabled" in text


@pytest.mark.asyncio
async def test_alert_set_valid_key(mock_ack, mock_respond, alert_config):
    command = {"text": "set idle_gpu_threshold_minutes 45"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    assert "Updated" in (mock_respond.responses[0]["text"] or "")

    config = await alert_config.get_config()
    assert config["idle_gpu_threshold_minutes"] == 45


@pytest.mark.asyncio
async def test_alert_set_invalid_key(mock_ack, mock_respond, alert_config):
    command = {"text": "set invalid_key 123"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "Invalid" in text


@pytest.mark.asyncio
async def test_alert_enable(mock_ack, mock_respond, alert_config):
    await alert_config.set_config("oom_alerts_enabled", "false")
    command = {"text": "enable oom_alerts"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    assert "Enabled" in (mock_respond.responses[0]["text"] or "")
    config = await alert_config.get_config()
    assert config["oom_alerts_enabled"] is True


@pytest.mark.asyncio
async def test_alert_disable(mock_ack, mock_respond, alert_config):
    command = {"text": "disable digest"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    assert "Disabled" in (mock_respond.responses[0]["text"] or "")
    config = await alert_config.get_config()
    assert config["digest_enabled"] is False


@pytest.mark.asyncio
async def test_alert_enable_invalid_type(mock_ack, mock_respond, alert_config):
    command = {"text": "enable nonexistent_type"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "Invalid" in text


@pytest.mark.asyncio
async def test_alert_history_empty(mock_ack, mock_respond, alert_config):
    command = {"text": "history"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    assert "No recent alerts" in (mock_respond.responses[0]["text"] or "")


@pytest.mark.asyncio
async def test_alert_history_with_data(mock_ack, mock_respond, alert_config):
    await alert_config.log_alert("a1", "idle_gpu", "warning", "Test idle alert")
    command = {"text": "history"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "idle_gpu" in text


@pytest.mark.asyncio
async def test_alert_history_by_type(mock_ack, mock_respond, alert_config):
    await alert_config.log_alert("a1", "idle_gpu", "warning", "idle")
    await alert_config.log_alert("a2", "oom", "critical", "oom")
    command = {"text": "history oom"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "oom" in text


@pytest.mark.asyncio
async def test_alert_channel_add(mock_ack, mock_respond, alert_config):
    command = {"text": "channel add C12345"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    assert "Subscribed" in (mock_respond.responses[0]["text"] or "")
    channels = await alert_config.get_notification_channels()
    assert "C12345" in channels


@pytest.mark.asyncio
async def test_alert_channel_add_slack_format(mock_ack, mock_respond, alert_config):
    command = {"text": "channel add <#C99999|gpu-alerts>"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    channels = await alert_config.get_notification_channels()
    assert "C99999" in channels


@pytest.mark.asyncio
async def test_alert_channel_remove(mock_ack, mock_respond, alert_config):
    await alert_config.add_notification_channel("C55555", "test", ["all"])
    command = {"text": "channel remove C55555"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    assert "Unsubscribed" in (mock_respond.responses[0]["text"] or "")
    channels = await alert_config.get_notification_channels()
    assert "C55555" not in channels


@pytest.mark.asyncio
async def test_alert_invalid_command(mock_ack, mock_respond, alert_config):
    command = {"text": "foobar"}
    await handle_alerts(mock_ack, mock_respond, command, alert_config)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "Usage" in text
