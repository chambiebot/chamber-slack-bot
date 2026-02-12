"""Tests for Slack Block Kit message formatters."""

import pytest
from datetime import datetime, timedelta

from chamber_slack.chamber_client import Alert, ClusterHealth, CostMetrics, GPUUtilization, Job
from chamber_slack.formatters import (
    format_alert_config_message,
    format_alert_notification,
    format_cost_breakdown_message,
    format_cost_message,
    format_daily_digest,
    format_error_message,
    format_jobs_detail_message,
    format_jobs_message,
    format_oom_alert,
    format_status_detail_message,
    format_status_message,
)


# --- Helpers ---

def _make_cluster(**overrides):
    defaults = dict(
        cluster_name="test-cluster",
        total_gpus=32,
        allocated_gpus=28,
        utilized_gpus=24,
        utilization_percent=85.7,
        idle_gpus=4,
        gpu_type="A100",
    )
    defaults.update(overrides)
    return GPUUtilization(**defaults)


def _make_job(**overrides):
    now = datetime.now()
    defaults = dict(
        job_id="job_001",
        name="test-job",
        status="running",
        gpus_allocated=8,
        gpu_type="A100",
        progress_percent=50.0,
        start_time=now - timedelta(hours=2),
        estimated_completion=now + timedelta(hours=2),
        user="test-user",
        cluster="test-cluster",
        namespace="default",
        peak_gpu_memory_percent=75.0,
    )
    defaults.update(overrides)
    return Job(**defaults)


# --- Status ---

def test_format_status_message():
    clusters = [_make_cluster()]
    blocks = format_status_message(clusters)
    assert len(blocks) > 0
    assert blocks[0]["type"] == "header"
    assert "GPU" in blocks[0]["text"]["text"]


def test_format_status_multiple_clusters():
    clusters = [
        _make_cluster(cluster_name="c1", total_gpus=64),
        _make_cluster(cluster_name="c2", total_gpus=32),
    ]
    blocks = format_status_message(clusters)
    text = str(blocks)
    assert "c1" in text
    assert "c2" in text


def test_format_status_zero_allocated():
    cluster = _make_cluster(allocated_gpus=0, utilized_gpus=0, utilization_percent=0)
    blocks = format_status_message([cluster])
    assert len(blocks) > 0


def test_format_status_detail_message():
    clusters = [_make_cluster()]
    health = [
        ClusterHealth(
            cluster_name="test-cluster",
            status="healthy",
            node_count=4,
            healthy_nodes=4,
            unhealthy_nodes=0,
            pending_pods=0,
            failed_pods=0,
        )
    ]
    blocks = format_status_detail_message(clusters, health)
    text = str(blocks)
    assert "Health" in text
    assert "HEALTHY" in text


# --- Jobs ---

def test_format_jobs_message_with_jobs():
    jobs = [_make_job()]
    blocks = format_jobs_message(jobs)
    assert len(blocks) > 0
    assert blocks[0]["type"] == "header"
    assert any("test-job" in str(b) for b in blocks)


def test_format_jobs_message_empty():
    blocks = format_jobs_message([])
    assert any("No active jobs" in str(b) for b in blocks)


def test_format_jobs_message_mixed_statuses():
    jobs = [
        _make_job(status="running"),
        _make_job(job_id="job_002", name="pending-job", status="pending", progress_percent=0),
    ]
    blocks = format_jobs_message(jobs)
    text = str(blocks)
    assert "running" in text.lower() or "pending" in text.lower()


def test_format_jobs_detail_message():
    job = _make_job(error_message="something went wrong")
    blocks = format_jobs_detail_message(job)
    text = str(blocks)
    assert "test-job" in text
    assert "something went wrong" in text


def test_format_jobs_detail_no_error():
    job = _make_job()
    blocks = format_jobs_detail_message(job)
    text = str(blocks)
    assert "Error" not in text


# --- Cost ---

def test_format_cost_message_within_budget():
    metrics = CostMetrics(
        current_spend=30_000,
        budget=60_000,
        budget_used_percent=50.0,
        forecast_month_end=45_000,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=8_571,
        daily_spend=1_000,
        spend_trend="stable",
    )
    blocks = format_cost_message(metrics)
    assert len(blocks) > 0
    text = str(blocks)
    assert "Within budget" in text


def test_format_cost_message_over_budget():
    metrics = CostMetrics(
        current_spend=65_000,
        budget=60_000,
        budget_used_percent=108.3,
        forecast_month_end=70_000,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=18_571,
        daily_spend=2_000,
        spend_trend="increasing",
    )
    blocks = format_cost_message(metrics)
    text = str(blocks)
    assert "exceeded" in text.lower()
    assert "Warning" in text


def test_format_cost_breakdown():
    breakdown = {
        "by_cluster": {"prod": 20_000.0, "dev": 5_000.0},
        "by_team": {"ml-team": 15_000.0, "nlp-team": 10_000.0},
    }
    blocks = format_cost_breakdown_message(breakdown)
    text = str(blocks)
    assert "prod" in text
    assert "ml-team" in text


# --- Alerts ---

def test_format_alert_notification():
    alert = Alert(
        alert_id="alert_001",
        alert_type="idle_gpu",
        severity="warning",
        message="8 GPUs idle in production cluster",
        details={"cluster": "production", "idle_gpus": 8},
        timestamp=datetime.now(),
    )
    blocks = format_alert_notification(alert)
    assert blocks[0]["type"] == "header"
    assert "Alert" in blocks[0]["text"]["text"]
    text = str(blocks)
    assert "WARNING" in text


def test_format_alert_notification_critical():
    alert = Alert(
        alert_id="alert_002",
        alert_type="oom",
        severity="critical",
        message="OOM kill detected",
        details={"job_id": "j1"},
        timestamp=datetime.now(),
    )
    blocks = format_alert_notification(alert)
    text = str(blocks)
    assert "CRITICAL" in text


def test_format_alert_config_message():
    config = {
        "idle_gpu_alerts_enabled": True,
        "idle_gpu_threshold_minutes": 30,
        "idle_gpu_utilization_threshold": 20,
        "oom_alerts_enabled": True,
        "job_completion_alerts_enabled": False,
        "cost_alerts_enabled": True,
        "cost_thresholds": [80, 90, 100],
        "failure_alerts_enabled": True,
        "digest_enabled": True,
        "digest_schedule": "daily",
        "digest_time": "09:00",
    }
    blocks = format_alert_config_message(config)
    text = str(blocks)
    assert "Enabled" in text
    assert "Disabled" in text  # job_completion is disabled


def test_format_oom_alert():
    event = {
        "job_id": "j1",
        "job_name": "big-model",
        "peak_memory_gb": 82,
        "gpu_memory_available_gb": 80,
        "cluster": "prod",
        "node": "node-1",
        "user": "ml-team",
        "timestamp": "2025-01-01T12:00:00",
    }
    blocks = format_oom_alert(event)
    text = str(blocks)
    assert "big-model" in text
    assert "OOM" in text


# --- Digest ---

def test_format_daily_digest():
    clusters = [_make_cluster()]
    jobs = [_make_job(), _make_job(job_id="j2", status="completed", progress_percent=100)]
    cost = CostMetrics(
        current_spend=40_000,
        budget=60_000,
        budget_used_percent=66.7,
        forecast_month_end=55_000,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=11_428,
        daily_spend=1_500,
        spend_trend="stable",
    )
    oom_events = [{"job_name": "oom-job", "cluster": "prod"}]
    blocks = format_daily_digest(clusters, jobs, cost, oom_events)
    text = str(blocks)
    assert "Digest" in text
    assert "oom-job" in text


def test_format_daily_digest_no_oom():
    clusters = [_make_cluster()]
    jobs = [_make_job()]
    cost = CostMetrics(
        current_spend=40_000,
        budget=60_000,
        budget_used_percent=66.7,
        forecast_month_end=55_000,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=11_428,
    )
    blocks = format_daily_digest(clusters, jobs, cost, [])
    text = str(blocks)
    # No OOM events section should be present (the "Failed/OOM" label is always shown)
    assert "OOM events in last 24h" not in text


# --- Error ---

def test_format_error_message():
    blocks = format_error_message("Something failed")
    assert len(blocks) == 1
    assert "Something failed" in blocks[0]["text"]["text"]
