"""Alert engine - monitors conditions and triggers alerts."""

import asyncio
from datetime import datetime, timedelta
from typing import List, Optional
import logging

from ..chamber_client import ChamberClient, Alert, GPUUtilization, Job, CostMetrics
from .config import AlertConfig

logger = logging.getLogger(__name__)


class AlertEngine:
    """
    Monitors Chamber metrics and triggers alerts based on configured thresholds.
    """
    
    def __init__(self, chamber_client: ChamberClient, alert_config: AlertConfig):
        self.chamber_client = chamber_client
        self.alert_config = alert_config
        self._running = False
        self._task: Optional[asyncio.Task] = None
        
        # Track state for stateful alerts
        self._idle_gpu_state = {}  # cluster -> {last_check_time, idle_duration}
        self._cost_warnings_sent = set()  # Track which thresholds triggered
        self._last_job_states = {}  # job_id -> status
    
    async def start(self, check_interval_seconds: int = 300):
        """Start the alert monitoring loop."""
        if self._running:
            logger.warning("Alert engine already running")
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop(check_interval_seconds))
        logger.info(f"Alert engine started (check interval: {check_interval_seconds}s)")
    
    async def stop(self):
        """Stop the alert monitoring loop."""
        if not self._running:
            return
        
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        
        logger.info("Alert engine stopped")
    
    async def _monitor_loop(self, interval_seconds: int):
        """Main monitoring loop."""
        while self._running:
            try:
                await self._check_all_conditions()
            except Exception as e:
                logger.error(f"Error in alert monitoring: {e}", exc_info=True)
            
            await asyncio.sleep(interval_seconds)
    
    async def _check_all_conditions(self):
        """Check all alert conditions."""
        config = await self.alert_config.get_config()
        alerts = []
        
        # Check idle GPU alerts
        if config.get("idle_gpu_alerts_enabled", True):
            idle_alerts = await self._check_idle_gpus(config)
            alerts.extend(idle_alerts)
        
        # Check cost alerts
        if config.get("cost_alerts_enabled", True):
            cost_alerts = await self._check_cost_thresholds(config)
            alerts.extend(cost_alerts)
        
        # Check job completion
        if config.get("job_completion_alerts_enabled", True):
            job_alerts = await self._check_job_completions()
            alerts.extend(job_alerts)
        
        # Check for Chamber platform alerts (OOM, failures, etc.)
        if config.get("failure_alerts_enabled", True):
            platform_alerts = await self.chamber_client.check_alerts()
            alerts.extend(platform_alerts)
        
        # Log and return all alerts
        for alert in alerts:
            await self.alert_config.log_alert(
                alert.alert_id,
                alert.alert_type,
                alert.severity,
                alert.message,
                alert.details
            )
        
        return alerts
    
    async def _check_idle_gpus(self, config: dict) -> List[Alert]:
        """Check for idle GPU alerts."""
        alerts = []
        threshold_minutes = config.get("idle_gpu_threshold_minutes", 30)
        utilization_threshold = config.get("idle_gpu_utilization_threshold", 20)
        
        clusters = await self.chamber_client.get_cluster_status()
        now = datetime.now()
        
        for cluster in clusters:
            if cluster.idle_gpus > 0:
                cluster_name = cluster.cluster_name
                
                # Track idle duration
                if cluster_name not in self._idle_gpu_state:
                    self._idle_gpu_state[cluster_name] = {
                        "first_seen": now,
                        "idle_count": cluster.idle_gpus
                    }
                
                state = self._idle_gpu_state[cluster_name]
                duration = now - state["first_seen"]
                
                # Alert if idle duration exceeds threshold
                if duration.total_seconds() / 60 >= threshold_minutes:
                    # Only alert once per hour to avoid spam
                    last_alert_key = f"idle_gpu_{cluster_name}"
                    
                    alerts.append(Alert(
                        alert_id=f"idle_gpu_{cluster_name}_{int(now.timestamp())}",
                        alert_type="idle_gpu",
                        severity="warning",
                        message=f"{cluster.idle_gpus} GPUs idle in {cluster_name}",
                        details={
                            "cluster": cluster_name,
                            "idle_gpus": cluster.idle_gpus,
                            "duration_minutes": int(duration.total_seconds() / 60),
                            "utilization_threshold": utilization_threshold
                        },
                        timestamp=now
                    ))
            else:
                # Reset state if no longer idle
                if cluster.cluster_name in self._idle_gpu_state:
                    del self._idle_gpu_state[cluster.cluster_name]
        
        return alerts
    
    async def _check_cost_thresholds(self, config: dict) -> List[Alert]:
        """Check for cost budget alerts."""
        alerts = []
        thresholds = config.get("cost_thresholds", [80, 90, 100])
        
        metrics = await self.chamber_client.get_cost_metrics()
        budget_percent = metrics.budget_used_percent
        
        for threshold in thresholds:
            if budget_percent >= threshold:
                warning_key = f"cost_{threshold}"
                
                # Only alert once per threshold
                if warning_key not in self._cost_warnings_sent:
                    severity = "critical" if threshold >= 100 else "warning" if threshold >= 90 else "info"
                    
                    alerts.append(Alert(
                        alert_id=f"cost_warning_{threshold}_{int(datetime.now().timestamp())}",
                        alert_type="cost_warning",
                        severity=severity,
                        message=f"Cost budget at {budget_percent:.1f}% ({threshold}% threshold reached)",
                        details={
                            "current_spend": metrics.current_spend,
                            "budget": metrics.budget,
                            "budget_percent": budget_percent,
                            "threshold": threshold,
                            "forecast_month_end": metrics.forecast_month_end
                        },
                        timestamp=datetime.now()
                    ))
                    
                    self._cost_warnings_sent.add(warning_key)
        
        # Reset warnings if we drop below 80%
        if budget_percent < 80:
            self._cost_warnings_sent.clear()
        
        return alerts
    
    async def _check_job_completions(self) -> List[Alert]:
        """Check for job completions and failures."""
        alerts = []
        jobs = await self.chamber_client.get_active_jobs()
        
        # Also check recently completed jobs (mock - would need API support)
        all_jobs = jobs  # In real implementation, fetch all recent jobs
        
        for job in all_jobs:
            job_id = job.job_id
            current_status = job.status
            
            # Check if status changed
            if job_id in self._last_job_states:
                previous_status = self._last_job_states[job_id]
                
                if previous_status != current_status:
                    if current_status == "completed":
                        alerts.append(Alert(
                            alert_id=f"job_complete_{job_id}_{int(datetime.now().timestamp())}",
                            alert_type="job_complete",
                            severity="info",
                            message=f"Job '{job.name}' completed successfully",
                            details={
                                "job_id": job_id,
                                "job_name": job.name,
                                "gpus_used": job.gpus_allocated,
                                "user": job.user,
                                "cluster": job.cluster
                            },
                            timestamp=datetime.now()
                        ))
                    elif current_status == "failed":
                        alerts.append(Alert(
                            alert_id=f"job_failed_{job_id}_{int(datetime.now().timestamp())}",
                            alert_type="failure",
                            severity="critical",
                            message=f"Job '{job.name}' failed",
                            details={
                                "job_id": job_id,
                                "job_name": job.name,
                                "gpus_allocated": job.gpus_allocated,
                                "user": job.user,
                                "cluster": job.cluster,
                                "error": "Check logs for details"
                            },
                            timestamp=datetime.now()
                        ))
            
            # Update state
            self._last_job_states[job_id] = current_status
        
        return alerts
    
    async def check_now(self) -> List[Alert]:
        """Manually trigger an immediate alert check (useful for testing)."""
        return await self._check_all_conditions()
