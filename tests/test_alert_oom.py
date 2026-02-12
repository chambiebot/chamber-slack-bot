"""Tests for OOM alert checker."""

from unittest.mock import AsyncMock

import pytest

from chamber_slack.alerts.oom import OOMChecker


@pytest.mark.asyncio
async def test_new_oom_events_generate_alerts():
    client = AsyncMock()
    client.get_oom_events = AsyncMock(
        return_value=[
            {
                "job_id": "j1",
                "job_name": "big-model",
                "timestamp": "2025-01-01T12:00:00",
                "peak_memory_gb": 82,
                "gpu_memory_available_gb": 80,
                "node": "node-1",
                "cluster": "prod",
                "user": "ml-team",
            }
        ]
    )

    checker = OOMChecker(client)
    alerts = await checker.check({})
    assert len(alerts) == 1
    assert alerts[0].alert_type == "oom"
    assert alerts[0].severity == "critical"
    assert "big-model" in alerts[0].message


@pytest.mark.asyncio
async def test_duplicate_events_not_alerted_twice():
    client = AsyncMock()
    event = {
        "job_id": "j1",
        "job_name": "big-model",
        "timestamp": "2025-01-01T12:00:00",
        "peak_memory_gb": 82,
        "gpu_memory_available_gb": 80,
        "node": "n1",
        "cluster": "prod",
        "user": "ml",
    }
    client.get_oom_events = AsyncMock(return_value=[event])

    checker = OOMChecker(client)
    alerts1 = await checker.check({})
    assert len(alerts1) == 1

    alerts2 = await checker.check({})
    assert len(alerts2) == 0


@pytest.mark.asyncio
async def test_no_oom_events():
    client = AsyncMock()
    client.get_oom_events = AsyncMock(return_value=[])

    checker = OOMChecker(client)
    alerts = await checker.check({})
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_reset_allows_re_alerting():
    client = AsyncMock()
    event = {
        "job_id": "j1",
        "job_name": "model",
        "timestamp": "2025-01-01T12:00:00",
        "peak_memory_gb": 82,
        "gpu_memory_available_gb": 80,
        "node": "n1",
        "cluster": "prod",
        "user": "ml",
    }
    client.get_oom_events = AsyncMock(return_value=[event])

    checker = OOMChecker(client)
    await checker.check({})
    checker.reset()
    alerts = await checker.check({})
    assert len(alerts) == 1
