"""Tests for Chamber API client."""

import pytest
from datetime import datetime

from chamber_slack.chamber_client import ChamberClient, GPUUtilization, Job, CostMetrics


@pytest.fixture
def chamber_client():
    """Create a Chamber client instance."""
    return ChamberClient(
        api_url="https://api.usechamber.io",
        api_key="test-key"
    )


@pytest.mark.asyncio
async def test_get_cluster_status(chamber_client):
    """Test getting cluster status."""
    clusters = await chamber_client.get_cluster_status()
    
    assert len(clusters) > 0
    assert all(isinstance(c, GPUUtilization) for c in clusters)
    
    # Check first cluster
    cluster = clusters[0]
    assert cluster.total_gpus > 0
    assert cluster.allocated_gpus <= cluster.total_gpus
    assert cluster.utilization_percent >= 0
    assert cluster.utilization_percent <= 100


@pytest.mark.asyncio
async def test_get_active_jobs(chamber_client):
    """Test getting active jobs."""
    jobs = await chamber_client.get_active_jobs()
    
    assert isinstance(jobs, list)
    assert all(isinstance(j, Job) for j in jobs)
    
    if jobs:
        job = jobs[0]
        assert job.job_id
        assert job.name
        assert job.status == "running"
        assert job.gpus_allocated > 0
        assert 0 <= job.progress_percent <= 100


@pytest.mark.asyncio
async def test_get_cost_metrics(chamber_client):
    """Test getting cost metrics."""
    metrics = await chamber_client.get_cost_metrics()
    
    assert isinstance(metrics, CostMetrics)
    assert metrics.current_spend >= 0
    assert metrics.budget > 0
    assert metrics.budget_used_percent >= 0
    assert metrics.cost_per_gpu_hour > 0


@pytest.mark.asyncio
async def test_get_job_details(chamber_client):
    """Test getting job details."""
    jobs = await chamber_client.get_active_jobs()
    
    if jobs:
        job_id = jobs[0].job_id
        job = await chamber_client.get_job_details(job_id)
        
        assert job is not None
        assert job.job_id == job_id


@pytest.mark.asyncio
async def test_check_alerts(chamber_client):
    """Test checking for alerts."""
    alerts = await chamber_client.check_alerts()
    
    assert isinstance(alerts, list)


@pytest.mark.asyncio
async def test_get_utilization_history(chamber_client):
    """Test getting utilization history."""
    history = await chamber_client.get_utilization_history(hours=12)
    
    assert len(history) == 12
    
    for entry in history:
        assert "timestamp" in entry
        assert "utilization_percent" in entry
        assert 0 <= entry["utilization_percent"] <= 100
