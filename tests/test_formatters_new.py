"""Tests for new formatter functions: thermal, NVLink, stalled, and dashboards."""

from datetime import datetime, timedelta

from chamber_slack.chamber_client import (
    ClusterHealth,
    CostMetrics,
    GPUNode,
    GPUUtilization,
    Job,
)
from chamber_slack.formatters import (
    format_gpu_dashboard,
    format_node_detail_dashboard,
    format_nvlink_error_alert,
    format_thermal_throttle_alert,
    format_training_stalled_alert,
)


def _make_clusters():
    return [
        GPUUtilization(
            cluster_name="prod-us-west-2",
            total_gpus=64,
            allocated_gpus=56,
            utilized_gpus=48,
            utilization_percent=85.7,
            idle_gpus=8,
            gpu_type="H100",
            nodes=[
                GPUNode(
                    node_id="prod-us-west-2-node-00",
                    gpu_type="H100",
                    gpu_memory_gb=80,
                    utilization_percent=92.0,
                    memory_used_percent=85.0,
                    temperature_celsius=75,
                    power_watts=350,
                    assigned_job="job_001",
                ),
                GPUNode(
                    node_id="prod-us-west-2-node-01",
                    gpu_type="H100",
                    gpu_memory_gb=80,
                    utilization_percent=10.0,
                    memory_used_percent=15.0,
                    temperature_celsius=40,
                    power_watts=80,
                    assigned_job=None,
                ),
            ],
        ),
    ]


def _make_health():
    return [
        ClusterHealth(
            cluster_name="prod-us-west-2",
            status="healthy",
            node_count=8,
            healthy_nodes=8,
            unhealthy_nodes=0,
            pending_pods=0,
            failed_pods=0,
        ),
    ]


def _make_jobs():
    now = datetime.now()
    return [
        Job(
            job_id="job_001",
            name="llama-finetune",
            status="running",
            gpus_allocated=16,
            gpu_type="H100",
            progress_percent=67.3,
            start_time=now - timedelta(hours=4),
            estimated_completion=now + timedelta(hours=2),
            user="ml-team",
            cluster="prod-us-west-2",
            peak_gpu_memory_percent=89.2,
        ),
    ]


def _make_cost():
    return CostMetrics(
        current_spend=47850.0,
        budget=60000.0,
        budget_used_percent=79.75,
        forecast_month_end=58200.0,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=13671,
        daily_spend=1595.0,
        spend_trend="increasing",
    )


# --- Thermal Throttle ---


def test_format_thermal_throttle_alert():
    event = {
        "node_id": "prod-node-03",
        "gpu_index": 2,
        "gpu_type": "H100",
        "temperature_celsius": 92,
        "throttle_reason": "thermal_slowdown",
        "clock_reduction_percent": 25,
        "cluster": "prod-us-west-2",
        "timestamp": "2025-01-15T10:00:00",
        "affected_job": "job_001",
    }
    blocks = format_thermal_throttle_alert(event)
    assert blocks[0]["type"] == "header"
    assert "Thermal" in blocks[0]["text"]["text"]
    # Check temperature is mentioned
    text_content = blocks[1]["text"]["text"]
    assert "92" in text_content
    assert "25%" in text_content


def test_thermal_alert_has_fields():
    event = {
        "node_id": "node-01",
        "gpu_index": 0,
        "gpu_type": "A100",
        "temperature_celsius": 90,
        "throttle_reason": "power_brake",
        "clock_reduction_percent": 15,
        "cluster": "train-east",
        "affected_job": "job_002",
    }
    blocks = format_thermal_throttle_alert(event)
    fields_block = blocks[2]
    assert fields_block["type"] == "section"
    assert "fields" in fields_block
    field_texts = [f["text"] for f in fields_block["fields"]]
    assert any("node-01" in t for t in field_texts)
    assert any("A100" in t for t in field_texts)


# --- NVLink Error ---


def test_format_nvlink_error_alert():
    event = {
        "node_id": "train-node-12",
        "gpu_pair": "GPU0-GPU1",
        "error_type": "replay_count",
        "error_count": 1247,
        "cluster": "train-east",
        "affected_job": "job_008",
    }
    blocks = format_nvlink_error_alert(event)
    assert blocks[0]["type"] == "header"
    assert "NVLink" in blocks[0]["text"]["text"]
    text = blocks[1]["text"]["text"]
    assert "1,247" in text
    assert "replay_count" in text


def test_nvlink_error_high_count_emoji():
    event = {
        "node_id": "node-01",
        "gpu_pair": "GPU0-GPU1",
        "error_type": "crc_error",
        "error_count": 50000,
        "cluster": "prod",
        "affected_job": "job_001",
    }
    blocks = format_nvlink_error_alert(event)
    text = blocks[1]["text"]["text"]
    assert ":rotating_light:" in text


def test_nvlink_warning_emoji():
    event = {
        "node_id": "node-01",
        "gpu_pair": "GPU0-GPU1",
        "error_type": "replay_count",
        "error_count": 500,
        "cluster": "prod",
        "affected_job": "job_001",
    }
    blocks = format_nvlink_error_alert(event)
    text = blocks[1]["text"]["text"]
    assert ":warning:" in text


# --- Training Stalled ---


def test_format_training_stalled_alert():
    details = {
        "job_id": "job_003",
        "job_name": "rl-policy-training",
        "cluster": "train-east",
        "user": "robotics-team",
        "gpus_allocated": 4,
        "steps_per_minute": 0,
        "steps_completed": 8200,
        "steps_total": 9000,
        "current_loss": 0.85,
        "stall_reasons": "zero throughput (0 steps/min); loss plateau at 0.85",
    }
    blocks = format_training_stalled_alert(details)
    assert blocks[0]["type"] == "header"
    assert "Stalled" in blocks[0]["text"]["text"]
    text = blocks[1]["text"]["text"]
    assert "rl-policy-training" in text
    assert "zero throughput" in text


def test_training_stalled_progress_section():
    details = {
        "job_id": "job_003",
        "job_name": "test-job",
        "cluster": "c1",
        "user": "team",
        "gpus_allocated": 4,
        "steps_per_minute": 0,
        "steps_completed": 500,
        "steps_total": 1000,
        "current_loss": 1.5,
        "stall_reasons": "zero throughput",
    }
    blocks = format_training_stalled_alert(details)
    progress_block = blocks[3]
    text = progress_block["text"]["text"]
    assert "50.0%" in text
    assert "500" in text
    assert "1,000" in text


# --- GPU Dashboard ---


def test_format_gpu_dashboard():
    clusters = _make_clusters()
    health = _make_health()
    jobs = _make_jobs()
    cost = _make_cost()
    blocks = format_gpu_dashboard(clusters, health, jobs, cost)
    assert blocks[0]["type"] == "header"
    assert "Dashboard" in blocks[0]["text"]["text"]
    # Should contain sections for fleet, clusters, jobs, cost
    all_text = " ".join(
        b.get("text", {}).get("text", "") for b in blocks if isinstance(b.get("text"), dict)
    )
    assert "Fleet" in all_text or "GPU" in all_text
    assert "prod-us-west-2" in all_text
    assert "Training" in all_text or "Jobs" in all_text
    assert "Cost" in all_text or "Spend" in all_text


def test_gpu_dashboard_has_footer():
    clusters = _make_clusters()
    health = _make_health()
    jobs = _make_jobs()
    cost = _make_cost()
    blocks = format_gpu_dashboard(clusters, health, jobs, cost)
    last_block = blocks[-1]
    assert last_block["type"] == "context"
    assert any("usechamber.io" in e["text"] for e in last_block["elements"])


def test_gpu_dashboard_job_section():
    clusters = _make_clusters()
    health = _make_health()
    jobs = _make_jobs()
    cost = _make_cost()
    blocks = format_gpu_dashboard(clusters, health, jobs, cost)
    # Should show running job count
    all_text = " ".join(str(b) for b in blocks)
    assert "llama-finetune" in all_text


# --- Node Detail Dashboard ---


def test_format_node_detail_dashboard():
    clusters = _make_clusters()
    blocks = format_node_detail_dashboard(clusters[0])
    assert blocks[0]["type"] == "header"
    assert "prod-us-west-2" in blocks[0]["text"]["text"]
    # Should show node details
    all_text = " ".join(str(b) for b in blocks)
    assert "prod-us-west-2-node-00" in all_text
    assert "prod-us-west-2-node-01" in all_text


def test_node_detail_idle_tag():
    clusters = _make_clusters()
    blocks = format_node_detail_dashboard(clusters[0])
    all_text = " ".join(str(b) for b in blocks)
    # Node-01 has 10% util — should be tagged idle
    assert "IDLE" in all_text


def test_node_detail_shows_metrics():
    clusters = _make_clusters()
    blocks = format_node_detail_dashboard(clusters[0])
    all_text = " ".join(str(b) for b in blocks)
    assert "Util:" in all_text
    assert "Mem:" in all_text
    assert "Temp:" in all_text
    assert "Power:" in all_text
