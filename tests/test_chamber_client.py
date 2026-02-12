"""Tests for Chamber API client."""

import pytest

from chamber_slack.chamber_client import (
    ChamberClient,
    ClusterHealth,
    CostMetrics,
    GPUNode,
    GPUUtilization,
    Job,
)


@pytest.mark.asyncio
async def test_get_cluster_status(chamber_client):
    clusters = await chamber_client.get_cluster_status()
    assert len(clusters) == 3
    assert all(isinstance(c, GPUUtilization) for c in clusters)

    for c in clusters:
        assert c.total_gpus > 0
        assert c.allocated_gpus <= c.total_gpus
        assert 0 <= c.utilization_percent <= 100
        assert c.idle_gpus >= 0
        assert c.gpu_type in ("A100", "H100")


@pytest.mark.asyncio
async def test_cluster_nodes_populated(chamber_client):
    clusters = await chamber_client.get_cluster_status()
    for c in clusters:
        assert len(c.nodes) > 0
        for node in c.nodes:
            assert isinstance(node, GPUNode)
            assert node.gpu_memory_gb > 0
            assert 0 <= node.utilization_percent <= 100


@pytest.mark.asyncio
async def test_get_cluster_health(chamber_client):
    health = await chamber_client.get_cluster_health()
    assert len(health) == 3
    assert all(isinstance(h, ClusterHealth) for h in health)
    statuses = {h.status for h in health}
    assert "healthy" in statuses


@pytest.mark.asyncio
async def test_get_active_jobs(chamber_client):
    jobs = await chamber_client.get_active_jobs()
    assert len(jobs) > 0
    assert all(isinstance(j, Job) for j in jobs)
    for j in jobs:
        assert j.status in ("running", "pending")
        assert j.gpus_allocated > 0


@pytest.mark.asyncio
async def test_get_all_jobs(chamber_client):
    all_jobs = await chamber_client.get_all_jobs()
    active = await chamber_client.get_active_jobs()
    assert len(all_jobs) >= len(active)
    statuses = {j.status for j in all_jobs}
    assert "completed" in statuses or "oom_killed" in statuses


@pytest.mark.asyncio
async def test_get_job_details_found(chamber_client):
    jobs = await chamber_client.get_active_jobs()
    job = await chamber_client.get_job_details(jobs[0].job_id)
    assert job is not None
    assert job.job_id == jobs[0].job_id


@pytest.mark.asyncio
async def test_get_job_details_not_found(chamber_client):
    job = await chamber_client.get_job_details("nonexistent_job")
    assert job is None


@pytest.mark.asyncio
async def test_get_jobs_by_user(chamber_client):
    jobs = await chamber_client.get_jobs_by_user("ml-team")
    assert len(jobs) > 0
    assert all(j.user == "ml-team" for j in jobs)


@pytest.mark.asyncio
async def test_get_jobs_by_user_empty(chamber_client):
    jobs = await chamber_client.get_jobs_by_user("nonexistent-team")
    assert jobs == []


@pytest.mark.asyncio
async def test_get_jobs_by_cluster(chamber_client):
    jobs = await chamber_client.get_jobs_by_cluster("prod-us-west-2")
    assert len(jobs) > 0
    assert all(j.cluster == "prod-us-west-2" for j in jobs)


@pytest.mark.asyncio
async def test_get_cost_metrics(chamber_client):
    metrics = await chamber_client.get_cost_metrics()
    assert isinstance(metrics, CostMetrics)
    assert metrics.current_spend > 0
    assert metrics.budget > 0
    assert metrics.budget_used_percent > 0
    assert metrics.cost_per_gpu_hour > 0
    assert metrics.daily_spend > 0
    assert metrics.spend_trend in ("increasing", "decreasing", "stable")


@pytest.mark.asyncio
async def test_get_cost_breakdown(chamber_client):
    breakdown = await chamber_client.get_cost_breakdown()
    assert "by_cluster" in breakdown
    assert "by_team" in breakdown
    assert len(breakdown["by_cluster"]) > 0
    assert len(breakdown["by_team"]) > 0
    assert all(isinstance(v, float) for v in breakdown["by_cluster"].values())


@pytest.mark.asyncio
async def test_check_alerts(chamber_client):
    alerts = await chamber_client.check_alerts()
    assert isinstance(alerts, list)


@pytest.mark.asyncio
async def test_get_oom_events(chamber_client):
    events = await chamber_client.get_oom_events(hours=24)
    assert len(events) > 0
    for e in events:
        assert "job_id" in e
        assert "job_name" in e
        assert "peak_memory_gb" in e
        assert "cluster" in e


@pytest.mark.asyncio
async def test_get_utilization_history(chamber_client):
    history = await chamber_client.get_utilization_history(hours=12)
    assert len(history) == 12
    for entry in history:
        assert "timestamp" in entry
        assert "utilization_percent" in entry
        assert 0 <= entry["utilization_percent"] <= 100
