"""Chamber API Client - interface to Chamber's platform API.

Currently uses mock data for development. Replace method bodies with real
httpx calls when integrating with the production Chamber API at api.usechamber.io.
"""

import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from pydantic import BaseModel


# --- Data Models ---


class GPUNode(BaseModel):
    """Individual GPU node in a cluster."""

    node_id: str
    gpu_type: str  # A100, H100, etc.
    gpu_memory_gb: int
    utilization_percent: float
    memory_used_percent: float
    temperature_celsius: int
    power_watts: int
    assigned_job: Optional[str] = None


class GPUUtilization(BaseModel):
    """GPU utilization metrics for a cluster."""

    cluster_name: str
    total_gpus: int
    allocated_gpus: int
    utilized_gpus: int
    utilization_percent: float
    idle_gpus: int  # Allocated but underutilized
    gpu_type: str = "A100"
    nodes: List[GPUNode] = []


class Job(BaseModel):
    """Training job information."""

    job_id: str
    name: str
    status: str  # running, completed, failed, pending, oom_killed
    gpus_allocated: int
    gpu_type: str = "A100"
    progress_percent: float
    start_time: datetime
    estimated_completion: Optional[datetime] = None
    user: str
    cluster: str
    namespace: str = "default"
    peak_gpu_memory_percent: float = 0.0
    exit_code: Optional[int] = None
    error_message: Optional[str] = None


class CostMetrics(BaseModel):
    """Cost and spend metrics."""

    current_spend: float
    budget: float
    budget_used_percent: float
    forecast_month_end: float
    cost_per_gpu_hour: float
    total_gpu_hours: float
    daily_spend: float = 0.0
    spend_trend: str = "stable"  # increasing, decreasing, stable


class Alert(BaseModel):
    """Alert event from the platform."""

    alert_id: str
    alert_type: str  # idle_gpu, job_complete, cost_warning, oom, failure
    severity: str  # info, warning, critical
    message: str
    details: Dict
    timestamp: datetime


class ClusterHealth(BaseModel):
    """Cluster health summary."""

    cluster_name: str
    status: str  # healthy, degraded, unhealthy
    node_count: int
    healthy_nodes: int
    unhealthy_nodes: int
    pending_pods: int
    failed_pods: int
    last_incident: Optional[datetime] = None


# --- Client ---


class ChamberClient:
    """Client for Chamber API.

    Currently mocked with realistic data. Replace with actual httpx calls
    when integrating with the real Chamber backend at api.usechamber.io.
    """

    def __init__(self, api_url: str, api_key: str):
        self.api_url = api_url
        self.api_key = api_key
        self._mock_jobs = self._generate_mock_jobs()

    async def get_cluster_status(self) -> List[GPUUtilization]:
        """Get GPU utilization across all clusters."""
        return [
            GPUUtilization(
                cluster_name="prod-us-west-2",
                total_gpus=64,
                allocated_gpus=56,
                utilized_gpus=48,
                utilization_percent=85.7,
                idle_gpus=8,
                gpu_type="H100",
                nodes=self._generate_mock_nodes("prod-us-west-2", 64, 8),
            ),
            GPUUtilization(
                cluster_name="train-us-east-1",
                total_gpus=128,
                allocated_gpus=112,
                utilized_gpus=108,
                utilization_percent=96.4,
                idle_gpus=4,
                gpu_type="A100",
                nodes=self._generate_mock_nodes("train-us-east-1", 128, 4),
            ),
            GPUUtilization(
                cluster_name="dev-eu-west-1",
                total_gpus=16,
                allocated_gpus=4,
                utilized_gpus=3,
                utilization_percent=75.0,
                idle_gpus=1,
                gpu_type="A100",
                nodes=self._generate_mock_nodes("dev-eu-west-1", 16, 1),
            ),
        ]

    async def get_cluster_health(self) -> List[ClusterHealth]:
        """Get health status for all clusters."""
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
            ClusterHealth(
                cluster_name="train-us-east-1",
                status="degraded",
                node_count=16,
                healthy_nodes=15,
                unhealthy_nodes=1,
                pending_pods=3,
                failed_pods=1,
                last_incident=datetime.now() - timedelta(hours=2),
            ),
            ClusterHealth(
                cluster_name="dev-eu-west-1",
                status="healthy",
                node_count=2,
                healthy_nodes=2,
                unhealthy_nodes=0,
                pending_pods=0,
                failed_pods=0,
            ),
        ]

    async def get_active_jobs(self) -> List[Job]:
        """Get all active training jobs."""
        return [job for job in self._mock_jobs if job.status in ("running", "pending")]

    async def get_all_jobs(self, limit: int = 20) -> List[Job]:
        """Get all recent jobs including completed/failed."""
        return self._mock_jobs[:limit]

    async def get_job_details(self, job_id: str) -> Optional[Job]:
        """Get details for a specific job."""
        for job in self._mock_jobs:
            if job.job_id == job_id:
                return job
        return None

    async def get_jobs_by_user(self, user: str) -> List[Job]:
        """Get jobs filtered by user/team."""
        return [job for job in self._mock_jobs if job.user == user]

    async def get_jobs_by_cluster(self, cluster: str) -> List[Job]:
        """Get jobs filtered by cluster."""
        return [job for job in self._mock_jobs if job.cluster == cluster]

    async def get_cost_metrics(self) -> CostMetrics:
        """Get current cost and spend metrics."""
        current_spend = 47_850.00
        budget = 60_000.00
        return CostMetrics(
            current_spend=current_spend,
            budget=budget,
            budget_used_percent=(current_spend / budget) * 100,
            forecast_month_end=58_200.00,
            cost_per_gpu_hour=3.50,
            total_gpu_hours=13_671,
            daily_spend=1_595.00,
            spend_trend="increasing",
        )

    async def get_cost_breakdown(self) -> Dict:
        """Get cost breakdown by cluster and team."""
        return {
            "by_cluster": {
                "prod-us-west-2": 28_500.00,
                "train-us-east-1": 16_200.00,
                "dev-eu-west-1": 3_150.00,
            },
            "by_team": {
                "ml-team": 22_400.00,
                "vision-team": 12_800.00,
                "nlp-team": 8_650.00,
                "robotics-team": 4_000.00,
            },
        }

    async def check_alerts(self) -> List[Alert]:
        """Check for active platform alerts (OOM, hardware failures, etc.)."""
        alerts = []
        # Simulate occasional alerts
        if random.random() > 0.7:
            alerts.append(
                Alert(
                    alert_id=f"platform_{int(datetime.now().timestamp())}",
                    alert_type="idle_gpu",
                    severity="warning",
                    message="8 GPUs idle in prod-us-west-2 cluster",
                    details={
                        "cluster": "prod-us-west-2",
                        "idle_gpus": 8,
                        "duration_minutes": 45,
                    },
                    timestamp=datetime.now(),
                )
            )
        return alerts

    async def get_oom_events(self, hours: int = 24) -> List[Dict]:
        """Get recent OOM (Out of Memory) events."""
        now = datetime.now()
        return [
            {
                "job_id": "job_007",
                "job_name": "llm-pretrain-65b",
                "timestamp": (now - timedelta(hours=3)).isoformat(),
                "gpu_memory_requested_gb": 80,
                "gpu_memory_available_gb": 80,
                "peak_memory_gb": 81.2,
                "node": "gpu-node-12",
                "cluster": "train-us-east-1",
                "user": "ml-team",
            },
            {
                "job_id": "job_009",
                "job_name": "diffusion-model-xl",
                "timestamp": (now - timedelta(hours=8)).isoformat(),
                "gpu_memory_requested_gb": 40,
                "gpu_memory_available_gb": 40,
                "peak_memory_gb": 42.5,
                "node": "gpu-node-05",
                "cluster": "prod-us-west-2",
                "user": "vision-team",
            },
        ]

    async def get_thermal_events(self, hours: int = 24) -> List[Dict]:
        """Get recent GPU thermal throttle events."""
        now = datetime.now()
        return [
            {
                "node_id": "prod-us-west-2-node-03",
                "gpu_index": 2,
                "gpu_type": "H100",
                "temperature_celsius": 92,
                "throttle_reason": "thermal_slowdown",
                "clock_reduction_percent": 25,
                "cluster": "prod-us-west-2",
                "timestamp": (now - timedelta(hours=1)).isoformat(),
                "affected_job": "job_001",
            },
            {
                "node_id": "train-us-east-1-node-07",
                "gpu_index": 0,
                "gpu_type": "A100",
                "temperature_celsius": 89,
                "throttle_reason": "power_brake",
                "clock_reduction_percent": 15,
                "cluster": "train-us-east-1",
                "timestamp": (now - timedelta(hours=4)).isoformat(),
                "affected_job": "job_003",
            },
        ]

    async def get_nvlink_errors(self, hours: int = 24) -> List[Dict]:
        """Get recent NVLink/interconnect error events."""
        now = datetime.now()
        return [
            {
                "node_id": "train-us-east-1-node-12",
                "gpu_pair": "GPU0-GPU1",
                "error_type": "replay_count",
                "error_count": 1247,
                "cluster": "train-us-east-1",
                "timestamp": (now - timedelta(hours=2)).isoformat(),
                "severity": "warning",
                "affected_job": "job_008",
            },
        ]

    async def get_training_metrics(self) -> List[Dict]:
        """Get training progress metrics for running jobs."""
        now = datetime.now()
        return [
            {
                "job_id": "job_001",
                "job_name": "llama-3.1-70b-finetune",
                "cluster": "prod-us-west-2",
                "user": "ml-team",
                "loss": 2.31,
                "loss_history": [2.45, 2.42, 2.40, 2.38, 2.35, 2.33, 2.31],
                "steps_completed": 4500,
                "steps_total": 10000,
                "steps_per_minute": 8.2,
                "last_checkpoint": (now - timedelta(minutes=15)).isoformat(),
                "last_log_update": (now - timedelta(minutes=2)).isoformat(),
                "gpus_allocated": 16,
            },
            {
                "job_id": "job_003",
                "job_name": "rl-policy-training",
                "cluster": "train-us-east-1",
                "user": "robotics-team",
                "loss": 0.85,
                "loss_history": [0.85, 0.85, 0.85, 0.85, 0.85, 0.85, 0.85],
                "steps_completed": 8200,
                "steps_total": 9000,
                "steps_per_minute": 0.0,
                "last_checkpoint": (now - timedelta(hours=1)).isoformat(),
                "last_log_update": (now - timedelta(minutes=45)).isoformat(),
                "gpus_allocated": 4,
            },
            {
                "job_id": "job_008",
                "job_name": "stable-diffusion-finetune",
                "cluster": "train-us-east-1",
                "user": "vision-team",
                "loss": 0.12,
                "loss_history": [0.18, 0.16, 0.15, 0.14, 0.13, 0.12, 0.12],
                "steps_completed": 3200,
                "steps_total": 7000,
                "steps_per_minute": 5.4,
                "last_checkpoint": (now - timedelta(minutes=30)).isoformat(),
                "last_log_update": (now - timedelta(minutes=1)).isoformat(),
                "gpus_allocated": 4,
            },
        ]

    async def get_utilization_history(self, hours: int = 24) -> List[Dict]:
        """Get historical utilization data."""
        history = []
        now = datetime.now()
        for i in range(hours):
            timestamp = now - timedelta(hours=hours - i)
            utilization = 70 + random.randint(-20, 25)
            history.append(
                {
                    "timestamp": timestamp.isoformat(),
                    "utilization_percent": max(0, min(100, utilization)),
                    "allocated_percent": max(0, min(100, utilization + random.randint(5, 15))),
                }
            )
        return history

    def _generate_mock_nodes(
        self, cluster: str, total: int, idle: int
    ) -> List[GPUNode]:
        """Generate mock GPU nodes for a cluster."""
        nodes = []
        for i in range(min(total, 8)):  # Cap at 8 for display
            is_idle = i < idle
            nodes.append(
                GPUNode(
                    node_id=f"{cluster}-node-{i:02d}",
                    gpu_type="H100" if "prod" in cluster else "A100",
                    gpu_memory_gb=80,
                    utilization_percent=random.uniform(5, 15) if is_idle else random.uniform(70, 99),
                    memory_used_percent=random.uniform(10, 25) if is_idle else random.uniform(60, 95),
                    temperature_celsius=random.randint(35, 45) if is_idle else random.randint(65, 85),
                    power_watts=random.randint(50, 100) if is_idle else random.randint(250, 400),
                    assigned_job=None if is_idle else f"job_{random.randint(1, 20):03d}",
                )
            )
        return nodes

    def _generate_mock_jobs(self) -> List[Job]:
        """Generate mock training jobs."""
        now = datetime.now()
        return [
            Job(
                job_id="job_001",
                name="llama-3.1-70b-finetune",
                status="running",
                gpus_allocated=16,
                gpu_type="H100",
                progress_percent=67.3,
                start_time=now - timedelta(hours=4),
                estimated_completion=now + timedelta(hours=2),
                user="ml-team",
                cluster="prod-us-west-2",
                namespace="training",
                peak_gpu_memory_percent=89.2,
            ),
            Job(
                job_id="job_002",
                name="image-classifier-v2",
                status="running",
                gpus_allocated=8,
                gpu_type="A100",
                progress_percent=23.8,
                start_time=now - timedelta(hours=1),
                estimated_completion=now + timedelta(hours=3),
                user="vision-team",
                cluster="prod-us-west-2",
                namespace="training",
                peak_gpu_memory_percent=72.1,
            ),
            Job(
                job_id="job_003",
                name="rl-policy-training",
                status="running",
                gpus_allocated=4,
                gpu_type="A100",
                progress_percent=91.2,
                start_time=now - timedelta(hours=8),
                estimated_completion=now + timedelta(minutes=30),
                user="robotics-team",
                cluster="train-us-east-1",
                namespace="research",
                peak_gpu_memory_percent=65.0,
            ),
            Job(
                job_id="job_004",
                name="bert-pretraining",
                status="completed",
                gpus_allocated=32,
                gpu_type="A100",
                progress_percent=100.0,
                start_time=now - timedelta(days=2),
                user="nlp-team",
                cluster="train-us-east-1",
                namespace="training",
                peak_gpu_memory_percent=91.5,
                exit_code=0,
            ),
            Job(
                job_id="job_005",
                name="speech-recognition-v3",
                status="pending",
                gpus_allocated=8,
                gpu_type="A100",
                progress_percent=0.0,
                start_time=now - timedelta(minutes=5),
                user="ml-team",
                cluster="train-us-east-1",
                namespace="training",
                peak_gpu_memory_percent=0.0,
            ),
            Job(
                job_id="job_006",
                name="gpt-neox-20b-eval",
                status="completed",
                gpus_allocated=4,
                gpu_type="A100",
                progress_percent=100.0,
                start_time=now - timedelta(hours=12),
                user="nlp-team",
                cluster="dev-eu-west-1",
                namespace="eval",
                peak_gpu_memory_percent=78.3,
                exit_code=0,
            ),
            Job(
                job_id="job_007",
                name="llm-pretrain-65b",
                status="oom_killed",
                gpus_allocated=64,
                gpu_type="A100",
                progress_percent=12.5,
                start_time=now - timedelta(hours=3),
                user="ml-team",
                cluster="train-us-east-1",
                namespace="training",
                peak_gpu_memory_percent=100.0,
                exit_code=137,
                error_message="OOMKilled: GPU memory exceeded",
            ),
            Job(
                job_id="job_008",
                name="stable-diffusion-finetune",
                status="running",
                gpus_allocated=4,
                gpu_type="A100",
                progress_percent=45.6,
                start_time=now - timedelta(hours=2),
                estimated_completion=now + timedelta(hours=2, minutes=30),
                user="vision-team",
                cluster="train-us-east-1",
                namespace="training",
                peak_gpu_memory_percent=82.7,
            ),
        ]
