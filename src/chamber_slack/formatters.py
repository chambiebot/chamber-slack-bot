"""Slack Block Kit message formatters."""

from typing import List, Dict, Any
from datetime import datetime
from .chamber_client import GPUUtilization, Job, CostMetrics, Alert


def format_status_message(clusters: List[GPUUtilization]) -> List[Dict[str, Any]]:
    """Format cluster status as Slack blocks."""
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🖥️ Chamber GPU Cluster Status",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Last updated:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            }
        },
        {"type": "divider"}
    ]
    
    # Calculate totals
    total_gpus = sum(c.total_gpus for c in clusters)
    total_allocated = sum(c.allocated_gpus for c in clusters)
    total_utilized = sum(c.utilized_gpus for c in clusters)
    total_idle = sum(c.idle_gpus for c in clusters)
    
    avg_utilization = (total_utilized / total_allocated * 100) if total_allocated > 0 else 0
    
    # Overall summary
    blocks.append({
        "type": "section",
        "fields": [
            {
                "type": "mrkdwn",
                "text": f"*Total GPUs:*\n{total_gpus}"
            },
            {
                "type": "mrkdwn",
                "text": f"*Allocated:*\n{total_allocated} ({total_allocated/total_gpus*100:.1f}%)"
            },
            {
                "type": "mrkdwn",
                "text": f"*Utilized:*\n{total_utilized} ({avg_utilization:.1f}%)"
            },
            {
                "type": "mrkdwn",
                "text": f"*Idle:*\n{total_idle} ⚠️" if total_idle > 0 else f"*Idle:*\n{total_idle} ✅"
            }
        ]
    })
    
    blocks.append({"type": "divider"})
    
    # Individual cluster details
    for cluster in clusters:
        status_emoji = "🟢" if cluster.utilization_percent > 80 else "🟡" if cluster.utilization_percent > 60 else "🔴"
        idle_warning = f" ⚠️ {cluster.idle_gpus} idle" if cluster.idle_gpus > 0 else ""
        
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"{status_emoji} *{cluster.cluster_name}*\n"
                        f"GPUs: {cluster.utilized_gpus}/{cluster.allocated_gpus} of {cluster.total_gpus} "
                        f"({cluster.utilization_percent:.1f}% utilized){idle_warning}"
            }
        })
    
    return blocks


def format_jobs_message(jobs: List[Job]) -> List[Dict[str, Any]]:
    """Format active jobs as Slack blocks."""
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🚀 Active Training Jobs",
                "emoji": True
            }
        }
    ]
    
    if not jobs:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "_No active jobs running._"
            }
        })
        return blocks
    
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*{len(jobs)} jobs running*"
        }
    })
    blocks.append({"type": "divider"})
    
    for job in jobs:
        progress_bar = _create_progress_bar(job.progress_percent)
        
        eta_text = ""
        if job.estimated_completion:
            time_remaining = job.estimated_completion - datetime.now()
            hours = int(time_remaining.total_seconds() // 3600)
            minutes = int((time_remaining.total_seconds() % 3600) // 60)
            eta_text = f"\n*ETA:* {hours}h {minutes}m remaining"
        
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*{job.name}*\n"
                        f"{progress_bar} {job.progress_percent:.1f}%{eta_text}\n"
                        f"🎮 {job.gpus_allocated} GPUs | 👤 {job.user} | 🏢 {job.cluster}"
            }
        })
    
    return blocks


def format_cost_message(metrics: CostMetrics) -> List[Dict[str, Any]]:
    """Format cost metrics as Slack blocks."""
    budget_percent = metrics.budget_used_percent
    
    # Choose emoji based on budget usage
    if budget_percent >= 100:
        status_emoji = "🔴"
        status_text = "Budget exceeded!"
    elif budget_percent >= 90:
        status_emoji = "🟠"
        status_text = "Approaching budget limit"
    elif budget_percent >= 80:
        status_emoji = "🟡"
        status_text = "80% of budget used"
    else:
        status_emoji = "🟢"
        status_text = "Within budget"
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "💰 Cost & Spend Overview",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"{status_emoji} *{status_text}*"
            }
        },
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": f"*Current Spend:*\n${metrics.current_spend:,.2f}"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Monthly Budget:*\n${metrics.budget:,.2f}"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Budget Used:*\n{budget_percent:.1f}%"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Forecast (Month End):*\n${metrics.forecast_month_end:,.2f}"
                }
            ]
        },
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": f"*Cost per GPU-hour:*\n${metrics.cost_per_gpu_hour:.2f}"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Total GPU-hours:*\n{metrics.total_gpu_hours:,}"
                }
            ]
        }
    ]
    
    # Add warning if forecast exceeds budget
    if metrics.forecast_month_end > metrics.budget:
        overage = metrics.forecast_month_end - metrics.budget
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"⚠️ *Warning:* Forecast exceeds budget by ${overage:,.2f}"
            }
        })
    
    return blocks


def format_alert_config_message(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Format alert configuration as Slack blocks."""
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "⚙️ Alert Configuration",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "Current alert thresholds and settings:"
            }
        },
        {"type": "divider"}
    ]
    
    # GPU idle alerts
    idle_enabled = config.get("idle_gpu_alerts_enabled", True)
    idle_threshold = config.get("idle_gpu_threshold_minutes", 30)
    idle_util = config.get("idle_gpu_utilization_threshold", 20)
    
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*🖥️ GPU Idle Alerts:* {'✅ Enabled' if idle_enabled else '❌ Disabled'}\n"
                    f"Trigger when GPU <{idle_util}% utilized for >{idle_threshold} minutes"
        }
    })
    
    # Job completion alerts
    job_complete_enabled = config.get("job_completion_alerts_enabled", True)
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*✅ Job Completion Alerts:* {'✅ Enabled' if job_complete_enabled else '❌ Disabled'}"
        }
    })
    
    # Cost alerts
    cost_enabled = config.get("cost_alerts_enabled", True)
    cost_thresholds = config.get("cost_thresholds", [80, 90, 100])
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*💰 Cost Budget Alerts:* {'✅ Enabled' if cost_enabled else '❌ Disabled'}\n"
                    f"Alert at: {', '.join(f'{t}%' for t in cost_thresholds)} of budget"
        }
    })
    
    # Failure alerts
    failure_enabled = config.get("failure_alerts_enabled", True)
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*🚨 OOM/Failure Alerts:* {'✅ Enabled' if failure_enabled else '❌ Disabled'}"
        }
    })
    
    # Digest schedule
    digest_enabled = config.get("digest_enabled", True)
    digest_schedule = config.get("digest_schedule", "daily")
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*📊 Utilization Digest:* {'✅ Enabled' if digest_enabled else '❌ Disabled'}\n"
                    f"Schedule: {digest_schedule.capitalize()}"
        }
    })
    
    return blocks


def format_alert_notification(alert: Alert) -> List[Dict[str, Any]]:
    """Format an alert notification as Slack blocks."""
    # Map severity to emoji
    severity_emoji = {
        "info": "ℹ️",
        "warning": "⚠️",
        "critical": "🚨"
    }
    
    emoji = severity_emoji.get(alert.severity, "ℹ️")
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"{emoji} Chamber Alert: {alert.alert_type.replace('_', ' ').title()}",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*{alert.message}*"
            }
        }
    ]
    
    # Add details if available
    if alert.details:
        detail_fields = []
        for key, value in alert.details.items():
            detail_fields.append({
                "type": "mrkdwn",
                "text": f"*{key.replace('_', ' ').title()}:*\n{value}"
            })
        
        if detail_fields:
            blocks.append({
                "type": "section",
                "fields": detail_fields
            })
    
    blocks.append({
        "type": "context",
        "elements": [
            {
                "type": "mrkdwn",
                "text": f"🕐 {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
            }
        ]
    })
    
    return blocks


def _create_progress_bar(percent: float, length: int = 10) -> str:
    """Create a text-based progress bar."""
    filled = int(percent / 100 * length)
    bar = "█" * filled + "░" * (length - filled)
    return f"`{bar}`"


def format_error_message(error_message: str) -> List[Dict[str, Any]]:
    """Format an error message as Slack blocks."""
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"❌ *Error:* {error_message}"
            }
        }
    ]
