"""Chamber API Client - interface to Chamber's platform."""

from typing import Dict, List, Optional
from datetime import datetime, timedelta
import random
from pydantic import BaseModel


class GPUUtilization(BaseModel):
    """GPU utilization metrics."""
    cluster_name: str
    total_gpus: int
    allocated_gpus: int
    utilized_gpus: int
    utilization_percent: float
    idle_gpus: int  # Allocated but underutilized


class Job(BaseModel):
    """Training job information."""
    job_id: str
    name: str
    status: str  # running, completed, failed, pending
    gpus_allocated: int
    progress_percent: float
    start_time: datetime
    estimated_completion: Optional[datetime] = None
    user: str
    cluster: str


class CostMetrics(BaseModel):
    """Cost and spend metrics."""
    current_spend: float
    budget: float
    budget_used_percent: float
    forecast_month_end: float
    cost_per_gpu_hour: float
    total_gpu_hours: float


class Alert(BaseModel):
    """Alert event."""
    alert_id: str
    alert_type: str  # idle_gpu, job_complete, cost_warning, oom, failure
    severity: str  # info, warning, critical
    message: str
    details: Dict
    timestamp: datetime


class ChamberClient:
    """
    Client for Chamber API.
    
    Currently mocked with realistic data. Replace with actual API calls
    when integrating with real Chamber backend.
    """
    
    def __init__(self, api_url: str, api_key: str):
        self.api_url = api_url
        self.api_key = api_key
        self._mock_jobs = self._generate_mock_jobs()
    
    async def get_cluster_status(self) -> List[GPUUtilization]:
        """Get GPU utilization across all clusters."""
        # Mock data - replace with actual API call
        clusters = [
            GPUUtilization(
                cluster_name="production-us-west",
                total_gpus=64,
                allocated_gpus=56,
                utilized_gpus=48,
                utilization_percent=85.7,
                idle_gpus=8
            ),
            GPUUtilization(
                cluster_name="training-us-east",
                total_gpus=32,
                allocated_gpus=28,
                utilized_gpus=26,
                utilization_percent=92.9,
                idle_gpus=2
            ),
            GPUUtilization(
                cluster_name="dev-eu-central",
                total_gpus=16,
                allocated_gpus=4,
                utilized_gpus=3,
                utilization_percent=75.0,
                idle_gpus=1
            ),
        ]
        return clusters
    
    async def get_active_jobs(self) -> List[Job]:
        """Get all active training jobs."""
        # Mock data - replace with actual API call
        return [job for job in self._mock_jobs if job.status == "running"]
    
    async def get_job_details(self, job_id: str) -> Optional[Job]:
        """Get details for a specific job."""
        for job in self._mock_jobs:
            if job.job_id == job_id:
                return job
        return None
    
    async def get_cost_metrics(self) -> CostMetrics:
        """Get current cost and spend metrics."""
        # Mock data - replace with actual API call
        current_spend = 47_850.00
        budget = 60_000.00
        
        return CostMetrics(
            current_spend=current_spend,
            budget=budget,
            budget_used_percent=(current_spend / budget) * 100,
            forecast_month_end=58_200.00,
            cost_per_gpu_hour=3.50,
            total_gpu_hours=13_671
        )
    
    async def check_alerts(self) -> List[Alert]:
        """Check for active alerts."""
        # Mock data - replace with actual API call
        alerts = []
        
        # Randomly generate some alerts for demo
        if random.random() > 0.7:
            alerts.append(Alert(
                alert_id="alert_001",
                alert_type="idle_gpu",
                severity="warning",
                message="8 GPUs idle in production-us-west cluster",
                details={
                    "cluster": "production-us-west",
                    "idle_gpus": 8,
                    "duration_minutes": 45
                },
                timestamp=datetime.now()
            ))
        
        return alerts
    
    async def get_utilization_history(self, hours: int = 24) -> List[Dict]:
        """Get historical utilization data."""
        # Mock time-series data
        history = []
        now = datetime.now()
        
        for i in range(hours):
            timestamp = now - timedelta(hours=hours - i)
            utilization = 70 + random.randint(-20, 25)
            history.append({
                "timestamp": timestamp.isoformat(),
                "utilization_percent": max(0, min(100, utilization))
            })
        
        return history
    
    def _generate_mock_jobs(self) -> List[Job]:
        """Generate mock training jobs."""
        now = datetime.now()
        
        return [
            Job(
                job_id="job_001",
                name="llama-3-70b-finetune",
                status="running",
                gpus_allocated=16,
                progress_percent=67.3,
                start_time=now - timedelta(hours=4),
                estimated_completion=now + timedelta(hours=2),
                user="ml-team",
                cluster="production-us-west"
            ),
            Job(
                job_id="job_002",
                name="image-classifier-v2",
                status="running",
                gpus_allocated=8,
                progress_percent=23.8,
                start_time=now - timedelta(hours=1),
                estimated_completion=now + timedelta(hours=3),
                user="vision-team",
                cluster="production-us-west"
            ),
            Job(
                job_id="job_003",
                name="rl-policy-training",
                status="running",
                gpus_allocated=4,
                progress_percent=91.2,
                start_time=now - timedelta(hours=8),
                estimated_completion=now + timedelta(minutes=30),
                user="robotics-team",
                cluster="training-us-east"
            ),
            Job(
                job_id="job_004",
                name="bert-pretraining",
                status="completed",
                gpus_allocated=32,
                progress_percent=100.0,
                start_time=now - timedelta(days=2),
                estimated_completion=None,
                user="nlp-team",
                cluster="production-us-west"
            ),
        ]
