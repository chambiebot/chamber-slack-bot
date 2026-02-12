"""Tests for GPU idle alert checker."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from chamber_slack.alerts.gpu_idle import GPUIdleChecker
from chamber_slack.chamber_client import GPUUtilization


def _make_cluster(name="test-cluster", idle_gpus=4, **kw):
    defaults = dict(
        cluster_name=name,
        total_gpus=32,
        allocated_gpus=28,
        utilized_gpus=24,
        utilization_percent=85.0,
        idle_gpus=idle_gpus,
        gpu_type="A100",
    )
    defaults.update(kw)
    return GPUUtilization(**defaults)


@pytest.mark.asyncio
async def test_no_alert_below_threshold():
    client = AsyncMock()
    client.get_cluster_status = AsyncMock(return_value=[_make_cluster(idle_gpus=4)])

    checker = GPUIdleChecker(client)
    config = {"idle_gpu_threshold_minutes": 30}

    # First check — starts tracking but no alert yet (0 duration)
    alerts = await checker.check(config)
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_alert_after_threshold():
    client = AsyncMock()
    client.get_cluster_status = AsyncMock(return_value=[_make_cluster(idle_gpus=8)])

    checker = GPUIdleChecker(client)
    config = {"idle_gpu_threshold_minutes": 30}

    # Prime the state with a past timestamp
    checker._idle_state["test-cluster"] = {
        "first_seen": datetime.now() - timedelta(minutes=35),
        "idle_count": 8,
    }

    alerts = await checker.check(config)
    assert len(alerts) == 1
    assert alerts[0].alert_type == "idle_gpu"
    assert alerts[0].severity == "warning"
    assert "8 GPUs idle" in alerts[0].message


@pytest.mark.asyncio
async def test_no_alert_when_zero_idle():
    client = AsyncMock()
    client.get_cluster_status = AsyncMock(return_value=[_make_cluster(idle_gpus=0)])

    checker = GPUIdleChecker(client)
    config = {"idle_gpu_threshold_minutes": 30}

    alerts = await checker.check(config)
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_state_clears_when_no_longer_idle():
    client = AsyncMock()

    checker = GPUIdleChecker(client)
    config = {"idle_gpu_threshold_minutes": 30}

    # Simulate previous idle state
    checker._idle_state["test-cluster"] = {
        "first_seen": datetime.now() - timedelta(minutes=60),
        "idle_count": 4,
    }

    # Now cluster is no longer idle
    client.get_cluster_status = AsyncMock(return_value=[_make_cluster(idle_gpus=0)])
    await checker.check(config)
    assert "test-cluster" not in checker._idle_state


@pytest.mark.asyncio
async def test_reset():
    client = AsyncMock()
    checker = GPUIdleChecker(client)
    checker._idle_state["x"] = {"first_seen": datetime.now(), "idle_count": 1}
    checker.reset()
    assert checker._idle_state == {}
