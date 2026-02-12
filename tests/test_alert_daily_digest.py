"""Tests for daily digest generator."""

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest

from chamber_slack.alerts.daily_digest import DailyDigestGenerator
from chamber_slack.chamber_client import CostMetrics, GPUUtilization, Job


@pytest.mark.asyncio
async def test_should_send_when_enabled_and_past_time():
    client = AsyncMock()
    gen = DailyDigestGenerator(client)
    config = {"digest_enabled": True, "digest_time": "00:00"}  # Midnight — always past

    result = await gen.should_send(config)
    assert result is True


@pytest.mark.asyncio
async def test_should_not_send_when_disabled():
    client = AsyncMock()
    gen = DailyDigestGenerator(client)
    config = {"digest_enabled": False, "digest_time": "00:00"}

    result = await gen.should_send(config)
    assert result is False


@pytest.mark.asyncio
async def test_should_not_send_before_time():
    client = AsyncMock()
    gen = DailyDigestGenerator(client)
    config = {"digest_enabled": True, "digest_time": "23:59"}

    now = datetime.now()
    if now.hour < 23:
        result = await gen.should_send(config)
        assert result is False


@pytest.mark.asyncio
async def test_should_not_send_twice_same_day():
    client = AsyncMock()
    gen = DailyDigestGenerator(client)
    gen._last_digest_date = datetime.now().strftime("%Y-%m-%d")
    config = {"digest_enabled": True, "digest_time": "00:00"}

    result = await gen.should_send(config)
    assert result is False


@pytest.mark.asyncio
async def test_generate_returns_blocks():
    client = AsyncMock()
    client.get_cluster_status = AsyncMock(
        return_value=[
            GPUUtilization(
                cluster_name="test",
                total_gpus=32,
                allocated_gpus=28,
                utilized_gpus=24,
                utilization_percent=85.0,
                idle_gpus=4,
            )
        ]
    )
    client.get_all_jobs = AsyncMock(
        return_value=[
            Job(
                job_id="j1",
                name="test",
                status="running",
                gpus_allocated=8,
                progress_percent=50.0,
                start_time=datetime.now(),
                user="ml",
                cluster="test",
            )
        ]
    )
    client.get_cost_metrics = AsyncMock(
        return_value=CostMetrics(
            current_spend=40_000,
            budget=60_000,
            budget_used_percent=66.7,
            forecast_month_end=55_000,
            cost_per_gpu_hour=3.50,
            total_gpu_hours=11_428,
        )
    )
    client.get_oom_events = AsyncMock(return_value=[])

    gen = DailyDigestGenerator(client)
    blocks = await gen.generate()

    assert isinstance(blocks, list)
    assert len(blocks) > 5
    assert any("Digest" in str(b) for b in blocks)
    # Should have set last_digest_date
    assert gen._last_digest_date == datetime.now().strftime("%Y-%m-%d")


@pytest.mark.asyncio
async def test_reset():
    client = AsyncMock()
    gen = DailyDigestGenerator(client)
    gen._last_digest_date = "2025-01-01"
    gen.reset()
    assert gen._last_digest_date is None
