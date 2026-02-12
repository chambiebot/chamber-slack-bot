"""Tests for job completion alert checker."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from chamber_slack.alerts.job_completion import JobCompletionChecker
from chamber_slack.chamber_client import Job


def _job(job_id="j1", status="running", **kw):
    defaults = dict(
        job_id=job_id,
        name="test-job",
        status=status,
        gpus_allocated=8,
        gpu_type="A100",
        progress_percent=50.0,
        start_time=datetime.now() - timedelta(hours=1),
        user="ml-team",
        cluster="prod",
    )
    defaults.update(kw)
    return Job(**defaults)


@pytest.mark.asyncio
async def test_detects_completion():
    client = AsyncMock()

    checker = JobCompletionChecker(client)
    # First call: job is running
    client.get_all_jobs = AsyncMock(return_value=[_job(status="running")])
    alerts = await checker.check({})
    assert len(alerts) == 0

    # Second call: job completed
    client.get_all_jobs = AsyncMock(return_value=[_job(status="completed", progress_percent=100)])
    alerts = await checker.check({})
    assert len(alerts) == 1
    assert alerts[0].alert_type == "job_complete"
    assert alerts[0].severity == "info"


@pytest.mark.asyncio
async def test_detects_failure():
    client = AsyncMock()
    checker = JobCompletionChecker(client)

    client.get_all_jobs = AsyncMock(return_value=[_job(status="running")])
    await checker.check({})

    client.get_all_jobs = AsyncMock(
        return_value=[_job(status="failed", exit_code=1, error_message="segfault")]
    )
    alerts = await checker.check({})
    assert len(alerts) == 1
    assert alerts[0].alert_type == "failure"
    assert alerts[0].severity == "critical"


@pytest.mark.asyncio
async def test_detects_oom_killed():
    client = AsyncMock()
    checker = JobCompletionChecker(client)

    client.get_all_jobs = AsyncMock(return_value=[_job(status="running")])
    await checker.check({})

    client.get_all_jobs = AsyncMock(
        return_value=[_job(status="oom_killed", exit_code=137, error_message="OOMKilled")]
    )
    alerts = await checker.check({})
    assert len(alerts) == 1
    assert alerts[0].alert_type == "oom"


@pytest.mark.asyncio
async def test_no_alert_on_first_check():
    """First check has no previous state, so no transition alerts."""
    client = AsyncMock()
    client.get_all_jobs = AsyncMock(return_value=[_job(status="completed")])

    checker = JobCompletionChecker(client)
    alerts = await checker.check({})
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_no_alert_when_status_unchanged():
    client = AsyncMock()
    client.get_all_jobs = AsyncMock(return_value=[_job(status="running")])

    checker = JobCompletionChecker(client)
    await checker.check({})
    alerts = await checker.check({})
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_reset():
    client = AsyncMock()
    checker = JobCompletionChecker(client)
    checker._last_states["j1"] = "running"
    checker.reset()
    assert checker._last_states == {}
