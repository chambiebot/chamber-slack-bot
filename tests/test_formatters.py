"""Tests for Slack message formatters."""

import pytest
from datetime import datetime, timedelta

from chamber_slack.chamber_client import GPUUtilization, Job, CostMetrics, Alert
from chamber_slack.formatters import (
    format_status_message,
    format_jobs_message,
    format_cost_message,
    format_alert_notification
)


def test_format_status_message():
    """Test status message formatting."""
    clusters = [
        GPUUtilization(
            cluster_name="test-cluster",
            total_gpus=32,
            allocated_gpus=28,
            utilized_gpus=24,
            utilization_percent=85.7,
            idle_gpus=4
        )
    ]
    
    blocks = format_status_message(clusters)
    
    assert len(blocks) > 0
    assert blocks[0]["type"] == "header"
    assert "GPU" in blocks[0]["text"]["text"]


def test_format_jobs_message_with_jobs():
    """Test jobs message formatting with active jobs."""
    now = datetime.now()
    jobs = [
        Job(
            job_id="job_001",
            name="test-job",
            status="running",
            gpus_allocated=8,
            progress_percent=50.0,
            start_time=now - timedelta(hours=2),
            estimated_completion=now + timedelta(hours=2),
            user="test-user",
            cluster="test-cluster"
        )
    ]
    
    blocks = format_jobs_message(jobs)
    
    assert len(blocks) > 0
    assert blocks[0]["type"] == "header"
    assert any("test-job" in str(block) for block in blocks)


def test_format_jobs_message_empty():
    """Test jobs message formatting with no jobs."""
    blocks = format_jobs_message([])
    
    assert len(blocks) > 0
    assert any("No active jobs" in str(block) for block in blocks)


def test_format_cost_message():
    """Test cost message formatting."""
    metrics = CostMetrics(
        current_spend=45000.00,
        budget=60000.00,
        budget_used_percent=75.0,
        forecast_month_end=58000.00,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=12857
    )
    
    blocks = format_cost_message(metrics)
    
    assert len(blocks) > 0
    assert blocks[0]["type"] == "header"
    assert "Cost" in blocks[0]["text"]["text"]


def test_format_cost_message_over_budget():
    """Test cost message formatting when over budget."""
    metrics = CostMetrics(
        current_spend=65000.00,
        budget=60000.00,
        budget_used_percent=108.3,
        forecast_month_end=70000.00,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=18571
    )
    
    blocks = format_cost_message(metrics)
    
    # Should include warning about exceeding budget
    assert any("exceeded" in str(block).lower() for block in blocks)


def test_format_alert_notification():
    """Test alert notification formatting."""
    alert = Alert(
        alert_id="alert_001",
        alert_type="idle_gpu",
        severity="warning",
        message="8 GPUs idle in production cluster",
        details={
            "cluster": "production",
            "idle_gpus": 8,
            "duration_minutes": 45
        },
        timestamp=datetime.now()
    )
    
    blocks = format_alert_notification(alert)
    
    assert len(blocks) > 0
    assert blocks[0]["type"] == "header"
    assert "Alert" in blocks[0]["text"]["text"]
