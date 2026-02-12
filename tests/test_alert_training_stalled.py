"""Tests for training stalled alert checker."""

import pytest

from chamber_slack.alerts.training_stalled import TrainingStalledChecker
from chamber_slack.chamber_client import ChamberClient


@pytest.fixture
def checker():
    client = ChamberClient(api_url="https://api.usechamber.io", api_key="test-key")
    return TrainingStalledChecker(client)


@pytest.mark.asyncio
async def test_detects_stalled_training(checker):
    """Should detect stalled jobs (zero throughput, loss plateau, stale logs)."""
    config = {"training_stall_threshold_minutes": 30}
    alerts = await checker.check(config)
    # Mock data: job_003 has 0 steps/min, stale logs (45m), and loss plateau
    assert len(alerts) >= 1
    stalled_job_ids = [a.details["job_id"] for a in alerts]
    assert "job_003" in stalled_job_ids


@pytest.mark.asyncio
async def test_healthy_jobs_not_flagged(checker):
    """Jobs making progress should not be flagged."""
    config = {"training_stall_threshold_minutes": 30}
    alerts = await checker.check(config)
    stalled_job_ids = [a.details["job_id"] for a in alerts]
    # job_001 is healthy (8.2 steps/min, changing loss, recent logs)
    assert "job_001" not in stalled_job_ids


@pytest.mark.asyncio
async def test_no_duplicate_alerts(checker):
    """Should not re-alert on same stalled job."""
    config = {"training_stall_threshold_minutes": 30}
    alerts1 = await checker.check(config)
    alerts2 = await checker.check(config)
    assert len(alerts1) >= 1
    assert len(alerts2) == 0


@pytest.mark.asyncio
async def test_alert_type_and_severity(checker):
    """Stalled alerts should have correct type and warning severity."""
    config = {"training_stall_threshold_minutes": 30}
    alerts = await checker.check(config)
    for alert in alerts:
        assert alert.alert_type == "training_stalled"
        assert alert.severity == "warning"


@pytest.mark.asyncio
async def test_stall_reasons_in_details(checker):
    """Alert details should include reasons for stall detection."""
    config = {"training_stall_threshold_minutes": 30}
    alerts = await checker.check(config)
    for alert in alerts:
        assert "stall_reasons" in alert.details
        assert len(alert.details["stall_reasons"]) > 0


@pytest.mark.asyncio
async def test_alert_details_complete(checker):
    """Alert details should include job metadata."""
    config = {"training_stall_threshold_minutes": 30}
    alerts = await checker.check(config)
    for alert in alerts:
        d = alert.details
        assert "job_id" in d
        assert "job_name" in d
        assert "cluster" in d
        assert "gpus_allocated" in d
        assert "steps_per_minute" in d


@pytest.mark.asyncio
async def test_high_threshold_ignores_stale_logs(checker):
    """With a very high stall threshold, stale logs alone shouldn't trigger
    unless other conditions also apply."""
    config = {"training_stall_threshold_minutes": 120}
    alerts = await checker.check(config)
    # job_003 still triggers because of zero throughput and loss plateau
    # even though the stale log check (45m < 120m) doesn't trigger
    stalled = [a for a in alerts if a.details["job_id"] == "job_003"]
    assert len(stalled) == 1
    assert "zero throughput" in stalled[0].details["stall_reasons"]


@pytest.mark.asyncio
async def test_reset(checker):
    """After reset, should re-alert on same stalled jobs."""
    config = {"training_stall_threshold_minutes": 30}
    await checker.check(config)
    checker.reset()
    alerts = await checker.check(config)
    assert len(alerts) >= 1
