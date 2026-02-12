"""Slack Block Kit message formatters for Chamber bot.

All functions return lists of Block Kit block dicts ready for Slack API.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from .chamber_client import (
    Alert,
    ClusterHealth,
    CostMetrics,
    GPUUtilization,
    Job,
)


def format_status_message(clusters: List[GPUUtilization]) -> List[Dict[str, Any]]:
    """Format cluster status as Slack blocks."""
    blocks: List[Dict[str, Any]] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Chamber GPU Cluster Status", "emoji": True},
        },
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"}
            ],
        },
        {"type": "divider"},
    ]

    # Totals
    total_gpus = sum(c.total_gpus for c in clusters)
    total_allocated = sum(c.allocated_gpus for c in clusters)
    total_utilized = sum(c.utilized_gpus for c in clusters)
    total_idle = sum(c.idle_gpus for c in clusters)
    avg_utilization = (total_utilized / total_allocated * 100) if total_allocated > 0 else 0

    blocks.append(
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Total GPUs:*\n{total_gpus}"},
                {"type": "mrkdwn", "text": f"*Allocated:*\n{total_allocated} ({total_allocated / total_gpus * 100:.0f}%)"},
                {"type": "mrkdwn", "text": f"*Active:*\n{total_utilized} ({avg_utilization:.1f}% util)"},
                {"type": "mrkdwn", "text": f"*Idle:*\n{total_idle}" + (" :warning:" if total_idle > 5 else "")},
            ],
        }
    )
    blocks.append({"type": "divider"})

    for cluster in clusters:
        emoji = _utilization_emoji(cluster.utilization_percent)
        idle_note = f"  |  :warning: {cluster.idle_gpus} idle" if cluster.idle_gpus > 0 else ""
        bar = _utilization_bar(cluster.utilization_percent)

        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"{emoji} *{cluster.cluster_name}* ({cluster.gpu_type})\n"
                        f"{bar} {cluster.utilization_percent:.1f}%\n"
                        f"{cluster.utilized_gpus}/{cluster.allocated_gpus} of {cluster.total_gpus} GPUs{idle_note}"
                    ),
                },
            }
        )

    return blocks


def format_status_detail_message(
    clusters: List[GPUUtilization], health: List[ClusterHealth]
) -> List[Dict[str, Any]]:
    """Format detailed cluster status including health info."""
    blocks = format_status_message(clusters)
    blocks.append({"type": "divider"})
    blocks.append(
        {"type": "header", "text": {"type": "plain_text", "text": "Cluster Health", "emoji": True}}
    )

    health_map = {h.cluster_name: h for h in health}
    for cluster in clusters:
        h = health_map.get(cluster.cluster_name)
        if not h:
            continue
        status_emoji = {"healthy": ":large_green_circle:", "degraded": ":large_yellow_circle:", "unhealthy": ":red_circle:"}.get(h.status, ":white_circle:")
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"{status_emoji} *{h.cluster_name}* — {h.status.upper()}\n"
                        f"Nodes: {h.healthy_nodes}/{h.node_count} healthy"
                        + (f"  |  Pending pods: {h.pending_pods}" if h.pending_pods else "")
                        + (f"  |  Failed pods: {h.failed_pods}" if h.failed_pods else "")
                    ),
                },
            }
        )
    return blocks


def format_jobs_message(jobs: List[Job]) -> List[Dict[str, Any]]:
    """Format active jobs as Slack blocks."""
    blocks: List[Dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": "Active Training Jobs", "emoji": True}},
    ]

    if not jobs:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "_No active jobs running._"}})
        return blocks

    running = [j for j in jobs if j.status == "running"]
    pending = [j for j in jobs if j.status == "pending"]
    summary_parts = []
    if running:
        summary_parts.append(f"{len(running)} running")
    if pending:
        summary_parts.append(f"{len(pending)} pending")
    total_gpus = sum(j.gpus_allocated for j in jobs)

    blocks.append(
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*{', '.join(summary_parts)}* | {total_gpus} GPUs allocated"},
        }
    )
    blocks.append({"type": "divider"})

    for job in jobs:
        bar = _progress_bar(job.progress_percent)
        eta = _format_eta(job.estimated_completion)
        status_emoji = _job_status_emoji(job.status)

        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"{status_emoji} *{job.name}* (`{job.job_id}`)\n"
                        f"{bar} {job.progress_percent:.1f}%{eta}\n"
                        f"{job.gpus_allocated}x {job.gpu_type}  |  {job.user}  |  {job.cluster}"
                    ),
                },
            }
        )

    return blocks


def format_jobs_detail_message(job: Job) -> List[Dict[str, Any]]:
    """Format a single job's detailed view."""
    status_emoji = _job_status_emoji(job.status)
    bar = _progress_bar(job.progress_percent)

    blocks: List[Dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": f"Job: {job.name}", "emoji": True}},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Status:*\n{status_emoji} {job.status}"},
                {"type": "mrkdwn", "text": f"*Job ID:*\n`{job.job_id}`"},
                {"type": "mrkdwn", "text": f"*GPUs:*\n{job.gpus_allocated}x {job.gpu_type}"},
                {"type": "mrkdwn", "text": f"*Cluster:*\n{job.cluster}"},
                {"type": "mrkdwn", "text": f"*User:*\n{job.user}"},
                {"type": "mrkdwn", "text": f"*Namespace:*\n{job.namespace}"},
            ],
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Progress:* {bar} {job.progress_percent:.1f}%"},
        },
    ]

    if job.peak_gpu_memory_percent > 0:
        mem_bar = _utilization_bar(job.peak_gpu_memory_percent)
        blocks.append(
            {"type": "section", "text": {"type": "mrkdwn", "text": f"*Peak GPU Memory:* {mem_bar} {job.peak_gpu_memory_percent:.1f}%"}}
        )

    if job.error_message:
        blocks.append(
            {"type": "section", "text": {"type": "mrkdwn", "text": f":x: *Error:* `{job.error_message}`"}}
        )

    blocks.append(
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"Started: {job.start_time.strftime('%Y-%m-%d %H:%M')}"}
            ],
        }
    )
    return blocks


def format_cost_message(metrics: CostMetrics) -> List[Dict[str, Any]]:
    """Format cost metrics as Slack blocks."""
    pct = metrics.budget_used_percent
    if pct >= 100:
        status_emoji, status_text = ":red_circle:", "Budget exceeded!"
    elif pct >= 90:
        status_emoji, status_text = ":large_orange_circle:", "Approaching budget limit"
    elif pct >= 80:
        status_emoji, status_text = ":large_yellow_circle:", "80%+ of budget used"
    else:
        status_emoji, status_text = ":large_green_circle:", "Within budget"

    blocks: List[Dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": "Cost & Spend Overview", "emoji": True}},
        {"type": "section", "text": {"type": "mrkdwn", "text": f"{status_emoji} *{status_text}*"}},
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Current Spend:*\n${metrics.current_spend:,.2f}"},
                {"type": "mrkdwn", "text": f"*Monthly Budget:*\n${metrics.budget:,.2f}"},
                {"type": "mrkdwn", "text": f"*Budget Used:*\n{_utilization_bar(pct)} {pct:.1f}%"},
                {"type": "mrkdwn", "text": f"*Forecast (EOM):*\n${metrics.forecast_month_end:,.2f}"},
            ],
        },
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Cost/GPU-hour:*\n${metrics.cost_per_gpu_hour:.2f}"},
                {"type": "mrkdwn", "text": f"*Total GPU-hours:*\n{metrics.total_gpu_hours:,.0f}"},
                {"type": "mrkdwn", "text": f"*Daily Spend:*\n${metrics.daily_spend:,.2f}"},
                {"type": "mrkdwn", "text": f"*Trend:*\n{_trend_emoji(metrics.spend_trend)} {metrics.spend_trend}"},
            ],
        },
    ]

    if metrics.forecast_month_end > metrics.budget:
        overage = metrics.forecast_month_end - metrics.budget
        blocks.append(
            {"type": "section", "text": {"type": "mrkdwn", "text": f":warning: *Warning:* Forecast exceeds budget by *${overage:,.2f}*"}}
        )

    return blocks


def format_cost_breakdown_message(breakdown: Dict) -> List[Dict[str, Any]]:
    """Format cost breakdown by cluster and team."""
    blocks: List[Dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": "Cost Breakdown", "emoji": True}},
        {"type": "divider"},
    ]

    # By cluster
    by_cluster = breakdown.get("by_cluster", {})
    if by_cluster:
        lines = [f"• *{name}:* ${cost:,.2f}" for name, cost in sorted(by_cluster.items(), key=lambda x: -x[1])]
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "*By Cluster:*\n" + "\n".join(lines)}})

    # By team
    by_team = breakdown.get("by_team", {})
    if by_team:
        lines = [f"• *{name}:* ${cost:,.2f}" for name, cost in sorted(by_team.items(), key=lambda x: -x[1])]
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "*By Team:*\n" + "\n".join(lines)}})

    return blocks


def format_alert_config_message(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Format alert configuration as Slack blocks."""
    blocks: List[Dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": "Alert Configuration", "emoji": True}},
        {"type": "section", "text": {"type": "mrkdwn", "text": "Current alert thresholds and notification settings:"}},
        {"type": "divider"},
    ]

    # GPU idle
    idle_on = config.get("idle_gpu_alerts_enabled", True)
    idle_min = config.get("idle_gpu_threshold_minutes", 30)
    idle_util = config.get("idle_gpu_utilization_threshold", 20)
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*GPU Idle Alerts:* {_toggle(idle_on)}\nTrigger when GPU <{idle_util}% util for >{idle_min} min"},
    })

    # OOM
    oom_on = config.get("oom_alerts_enabled", True)
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*OOM Alerts:* {_toggle(oom_on)}\nAlert on GPU out-of-memory kills"},
    })

    # Job completion
    job_on = config.get("job_completion_alerts_enabled", True)
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*Job Completion Alerts:* {_toggle(job_on)}"},
    })

    # Cost
    cost_on = config.get("cost_alerts_enabled", True)
    thresholds = config.get("cost_thresholds", [80, 90, 100])
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*Cost Budget Alerts:* {_toggle(cost_on)}\nThresholds: {', '.join(f'{t}%' for t in thresholds)}",
        },
    })

    # Failure
    fail_on = config.get("failure_alerts_enabled", True)
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*Failure Alerts:* {_toggle(fail_on)}"},
    })

    # Thermal throttle
    thermal_on = config.get("thermal_throttle_alerts_enabled", True)
    thermal_temp = config.get("thermal_throttle_temp_celsius", 85)
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*Thermal Throttle Alerts:* {_toggle(thermal_on)}\nTrigger when GPU temp >= {thermal_temp}C"},
    })

    # NVLink errors
    nvlink_on = config.get("nvlink_error_alerts_enabled", True)
    nvlink_thresh = config.get("nvlink_error_threshold", 100)
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*NVLink Error Alerts:* {_toggle(nvlink_on)}\nTrigger when error count >= {nvlink_thresh}"},
    })

    # Training stalled
    stall_on = config.get("training_stalled_alerts_enabled", True)
    stall_min = config.get("training_stall_threshold_minutes", 30)
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*Training Stalled Alerts:* {_toggle(stall_on)}\nTrigger after {stall_min} min without progress"},
    })

    # Digest
    digest_on = config.get("digest_enabled", True)
    digest_sched = config.get("digest_schedule", "daily")
    digest_time = config.get("digest_time", "09:00")
    blocks.append({
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*Daily Digest:* {_toggle(digest_on)}\nSchedule: {digest_sched} at {digest_time}",
        },
    })

    return blocks


def format_alert_notification(alert: Alert) -> List[Dict[str, Any]]:
    """Format an alert notification for posting to a channel."""
    severity_emoji = {"info": ":information_source:", "warning": ":warning:", "critical": ":rotating_light:"}
    emoji = severity_emoji.get(alert.severity, ":information_source:")
    severity_label = alert.severity.upper()

    blocks: List[Dict[str, Any]] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"Chamber Alert: {alert.alert_type.replace('_', ' ').title()}", "emoji": True},
        },
        {"type": "section", "text": {"type": "mrkdwn", "text": f"{emoji} *[{severity_label}]* {alert.message}"}},
    ]

    if alert.details:
        fields = [
            {"type": "mrkdwn", "text": f"*{key.replace('_', ' ').title()}:*\n{value}"}
            for key, value in alert.details.items()
        ]
        # Slack allows max 10 fields per section
        for i in range(0, len(fields), 10):
            blocks.append({"type": "section", "fields": fields[i : i + 10]})

    blocks.append({
        "type": "context",
        "elements": [{"type": "mrkdwn", "text": f"{alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}  |  Alert ID: {alert.alert_id}"}],
    })
    return blocks


def format_oom_alert(event: Dict) -> List[Dict[str, Any]]:
    """Format an OOM event notification."""
    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "OOM Alert: GPU Memory Exceeded", "emoji": True},
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f":rotating_light: *Job `{event.get('job_name', 'unknown')}` killed — out of GPU memory*\n"
                    f"Peak: {event.get('peak_memory_gb', '?')} GB / {event.get('gpu_memory_available_gb', '?')} GB available"
                ),
            },
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Job ID:*\n`{event.get('job_id', 'N/A')}`"},
                {"type": "mrkdwn", "text": f"*Cluster:*\n{event.get('cluster', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*Node:*\n{event.get('node', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*User:*\n{event.get('user', 'N/A')}"},
            ],
        },
        {
            "type": "context",
            "elements": [{"type": "mrkdwn", "text": f"Timestamp: {event.get('timestamp', 'N/A')}"}],
        },
    ]


def format_daily_digest(
    clusters: List[GPUUtilization],
    jobs: List[Job],
    cost: CostMetrics,
    oom_events: List[Dict],
) -> List[Dict[str, Any]]:
    """Format the daily utilization digest."""
    total_gpus = sum(c.total_gpus for c in clusters)
    total_utilized = sum(c.utilized_gpus for c in clusters)
    total_idle = sum(c.idle_gpus for c in clusters)
    avg_util = (total_utilized / total_gpus * 100) if total_gpus > 0 else 0

    running_jobs = [j for j in jobs if j.status == "running"]
    completed_jobs = [j for j in jobs if j.status == "completed"]
    failed_jobs = [j for j in jobs if j.status in ("failed", "oom_killed")]

    blocks: List[Dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": "Daily GPU Infrastructure Digest", "emoji": True}},
        {
            "type": "context",
            "elements": [{"type": "mrkdwn", "text": f"{datetime.now().strftime('%A, %B %d, %Y')}  |  Powered by Chamber"}],
        },
        {"type": "divider"},
        # GPU summary
        {"type": "section", "text": {"type": "mrkdwn", "text": "*GPU Utilization*"}},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Avg Utilization:*\n{_utilization_bar(avg_util)} {avg_util:.1f}%"},
                {"type": "mrkdwn", "text": f"*Total GPUs:*\n{total_gpus}"},
                {"type": "mrkdwn", "text": f"*Idle GPUs:*\n{total_idle}" + (" :warning:" if total_idle > 5 else "")},
                {"type": "mrkdwn", "text": f"*Clusters:*\n{len(clusters)}"},
            ],
        },
        {"type": "divider"},
        # Jobs summary
        {"type": "section", "text": {"type": "mrkdwn", "text": "*Jobs Summary*"}},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Running:*\n{len(running_jobs)}"},
                {"type": "mrkdwn", "text": f"*Completed:*\n{len(completed_jobs)}"},
                {"type": "mrkdwn", "text": f"*Failed/OOM:*\n{len(failed_jobs)}" + (" :x:" if failed_jobs else "")},
                {"type": "mrkdwn", "text": f"*GPUs in use:*\n{sum(j.gpus_allocated for j in running_jobs)}"},
            ],
        },
        {"type": "divider"},
        # Cost summary
        {"type": "section", "text": {"type": "mrkdwn", "text": "*Cost Summary*"}},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*MTD Spend:*\n${cost.current_spend:,.2f}"},
                {"type": "mrkdwn", "text": f"*Budget:*\n${cost.budget:,.2f} ({cost.budget_used_percent:.0f}%)"},
                {"type": "mrkdwn", "text": f"*Forecast:*\n${cost.forecast_month_end:,.2f}"},
                {"type": "mrkdwn", "text": f"*Daily Spend:*\n${cost.daily_spend:,.2f}"},
            ],
        },
    ]

    # OOM section if any
    if oom_events:
        blocks.append({"type": "divider"})
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f":rotating_light: *{len(oom_events)} OOM events in last 24h:*\n"
                    + "\n".join(f"• `{e.get('job_name', '?')}` on {e.get('cluster', '?')}" for e in oom_events[:5]),
                },
            }
        )

    blocks.append(
        {"type": "context", "elements": [{"type": "mrkdwn", "text": "Generated by Chamber Slack Bot | usechamber.io"}]}
    )
    return blocks


def format_thermal_throttle_alert(event: Dict) -> List[Dict[str, Any]]:
    """Format a GPU thermal throttle alert notification."""
    temp = event.get("temperature_celsius", "?")
    temp_bar = _temperature_bar(temp if isinstance(temp, (int, float)) else 0)
    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Thermal Alert: GPU Throttling", "emoji": True},
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f":fire: *GPU thermal throttle detected*\n"
                    f"Temperature: {temp_bar} {temp}C\n"
                    f"Clock reduced by {event.get('clock_reduction_percent', '?')}% ({event.get('throttle_reason', 'unknown')})"
                ),
            },
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Node:*\n`{event.get('node_id', 'N/A')}`"},
                {"type": "mrkdwn", "text": f"*GPU Index:*\n{event.get('gpu_index', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*GPU Type:*\n{event.get('gpu_type', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*Cluster:*\n{event.get('cluster', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*Affected Job:*\n`{event.get('affected_job', 'N/A')}`"},
            ],
        },
        {
            "type": "context",
            "elements": [{"type": "mrkdwn", "text": f"Timestamp: {event.get('timestamp', 'N/A')}"}],
        },
    ]


def format_nvlink_error_alert(event: Dict) -> List[Dict[str, Any]]:
    """Format an NVLink error alert notification."""
    error_count = event.get("error_count", 0)
    severity_emoji = ":rotating_light:" if error_count >= 10000 else ":warning:"
    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "NVLink Alert: Interconnect Errors", "emoji": True},
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"{severity_emoji} *NVLink errors detected between GPUs*\n"
                    f"Error type: `{event.get('error_type', 'unknown')}` | Count: *{error_count:,}*"
                ),
            },
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Node:*\n`{event.get('node_id', 'N/A')}`"},
                {"type": "mrkdwn", "text": f"*GPU Pair:*\n{event.get('gpu_pair', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*Cluster:*\n{event.get('cluster', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*Affected Job:*\n`{event.get('affected_job', 'N/A')}`"},
            ],
        },
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"Timestamp: {event.get('timestamp', 'N/A')}  |  High NVLink errors may cause training slowdowns or data corruption"},
            ],
        },
    ]


def format_training_stalled_alert(details: Dict) -> List[Dict[str, Any]]:
    """Format a training stalled alert notification."""
    steps_done = details.get("steps_completed", 0)
    steps_total = details.get("steps_total", 0)
    progress_pct = (steps_done / steps_total * 100) if steps_total > 0 else 0
    bar = _progress_bar(progress_pct)

    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Training Alert: Job Stalled", "emoji": True},
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f":warning: *Training job appears stalled*\n"
                    f"Job `{details.get('job_name', 'unknown')}` has stopped making progress\n"
                    f"Reason: {details.get('stall_reasons', 'unknown')}"
                ),
            },
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Job ID:*\n`{details.get('job_id', 'N/A')}`"},
                {"type": "mrkdwn", "text": f"*Cluster:*\n{details.get('cluster', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*User:*\n{details.get('user', 'N/A')}"},
                {"type": "mrkdwn", "text": f"*GPUs:*\n{details.get('gpus_allocated', 'N/A')}"},
            ],
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"*Progress:* {bar} {progress_pct:.1f}% ({steps_done:,}/{steps_total:,} steps)\n"
                    f"*Throughput:* {details.get('steps_per_minute', 0)} steps/min\n"
                    f"*Current Loss:* {details.get('current_loss', 'N/A')}"
                ),
            },
        },
    ]


def format_gpu_dashboard(
    clusters: List[GPUUtilization],
    health: List[ClusterHealth],
    jobs: List[Job],
    cost: CostMetrics,
) -> List[Dict[str, Any]]:
    """Format a rich GPU infrastructure dashboard as Slack Block Kit blocks."""
    total_gpus = sum(c.total_gpus for c in clusters)
    total_allocated = sum(c.allocated_gpus for c in clusters)
    total_utilized = sum(c.utilized_gpus for c in clusters)
    total_idle = sum(c.idle_gpus for c in clusters)
    avg_util = (total_utilized / total_allocated * 100) if total_allocated > 0 else 0

    running_jobs = [j for j in jobs if j.status == "running"]
    pending_jobs = [j for j in jobs if j.status == "pending"]
    failed_jobs = [j for j in jobs if j.status in ("failed", "oom_killed")]

    health_map = {h.cluster_name: h for h in health}
    healthy_count = sum(1 for h in health if h.status == "healthy")
    degraded_count = sum(1 for h in health if h.status == "degraded")

    # Overall health indicator
    if degraded_count == 0 and not failed_jobs:
        overall_emoji, overall_text = ":large_green_circle:", "All Systems Operational"
    elif degraded_count > 0 or failed_jobs:
        overall_emoji, overall_text = ":large_yellow_circle:", "Degraded Performance"
    else:
        overall_emoji, overall_text = ":red_circle:", "Issues Detected"

    blocks: List[Dict[str, Any]] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Chamber GPU Dashboard", "emoji": True},
        },
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"{overall_emoji} {overall_text}  |  {datetime.now().strftime('%Y-%m-%d %H:%M UTC')}  |  Powered by Chamber"},
            ],
        },
        {"type": "divider"},
        # ---- GPU Fleet Overview ----
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*:gpu: GPU Fleet Overview*"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Total GPUs:*\n{total_gpus}"},
                {"type": "mrkdwn", "text": f"*Allocated:*\n{total_allocated} ({total_allocated / total_gpus * 100:.0f}%)"},
                {"type": "mrkdwn", "text": f"*Active:*\n{_utilization_bar(avg_util)} {avg_util:.1f}%"},
                {"type": "mrkdwn", "text": f"*Idle:*\n{total_idle}" + (" :warning:" if total_idle > 5 else " :white_check_mark:")},
            ],
        },
        {"type": "divider"},
    ]

    # ---- Per-Cluster Breakdown ----
    for cluster in clusters:
        h = health_map.get(cluster.cluster_name)
        health_emoji = ":large_green_circle:"
        if h:
            health_emoji = {
                "healthy": ":large_green_circle:",
                "degraded": ":large_yellow_circle:",
                "unhealthy": ":red_circle:",
            }.get(h.status, ":white_circle:")

        util_emoji = _utilization_emoji(cluster.utilization_percent)
        bar = _utilization_bar(cluster.utilization_percent)
        idle_str = f":warning: {cluster.idle_gpus} idle" if cluster.idle_gpus > 0 else ":white_check_mark: none idle"

        cluster_text = (
            f"{health_emoji} *{cluster.cluster_name}*  |  {cluster.gpu_type}\n"
            f"Utilization: {bar} {cluster.utilization_percent:.1f}%\n"
            f"GPUs: {cluster.utilized_gpus}/{cluster.allocated_gpus}/{cluster.total_gpus} (active/alloc/total)  |  {idle_str}"
        )

        if h and h.status != "healthy":
            cluster_text += f"\n:information_source: {h.unhealthy_nodes} unhealthy node(s), {h.pending_pods} pending pod(s)"

        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": cluster_text}})

    blocks.append({"type": "divider"})

    # ---- Training Jobs ----
    blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "*:rocket: Training Jobs*"}})
    blocks.append(
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Running:*\n{len(running_jobs)}"},
                {"type": "mrkdwn", "text": f"*Pending:*\n{len(pending_jobs)}"},
                {"type": "mrkdwn", "text": f"*Failed/OOM:*\n{len(failed_jobs)}" + (" :x:" if failed_jobs else "")},
                {"type": "mrkdwn", "text": f"*GPUs in use:*\n{sum(j.gpus_allocated for j in running_jobs)}"},
            ],
        }
    )

    # Top running jobs
    for job in running_jobs[:3]:
        bar = _progress_bar(job.progress_percent)
        eta = _format_eta(job.estimated_completion)
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f":arrow_forward: *{job.name}*  |  {job.gpus_allocated}x {job.gpu_type}\n"
                        f"{bar} {job.progress_percent:.1f}%{eta}  |  {job.user}"
                    ),
                },
            }
        )

    blocks.append({"type": "divider"})

    # ---- Cost Summary ----
    pct = cost.budget_used_percent
    cost_emoji = ":large_green_circle:" if pct < 80 else (":large_yellow_circle:" if pct < 90 else ":red_circle:")
    blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "*:moneybag: Cost Summary*"}})
    blocks.append(
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*MTD Spend:*\n${cost.current_spend:,.2f}"},
                {"type": "mrkdwn", "text": f"*Budget:*\n{cost_emoji} {_utilization_bar(pct)} {pct:.1f}%"},
                {"type": "mrkdwn", "text": f"*Forecast:*\n${cost.forecast_month_end:,.2f}"},
                {"type": "mrkdwn", "text": f"*Trend:*\n{_trend_emoji(cost.spend_trend)} {cost.spend_trend}"},
            ],
        }
    )

    # Footer
    blocks.append({"type": "divider"})
    blocks.append(
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": "Chamber GPU Dashboard  |  usechamber.io  |  `/chamber status` for details"},
            ],
        }
    )

    return blocks


def format_node_detail_dashboard(cluster: GPUUtilization) -> List[Dict[str, Any]]:
    """Format per-node GPU details for a single cluster."""
    blocks: List[Dict[str, Any]] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"Node Details: {cluster.cluster_name}", "emoji": True},
        },
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"{cluster.gpu_type}  |  {cluster.total_gpus} GPUs  |  {datetime.now().strftime('%H:%M UTC')}"},
            ],
        },
        {"type": "divider"},
    ]

    for node in cluster.nodes:
        util_bar = _utilization_bar(node.utilization_percent)
        mem_bar = _utilization_bar(node.memory_used_percent)
        temp_bar = _temperature_bar(node.temperature_celsius)

        idle_tag = "  :zzz: IDLE" if node.utilization_percent < 20 else ""
        hot_tag = "  :fire: HOT" if node.temperature_celsius >= 85 else ""
        job_str = f"`{node.assigned_job}`" if node.assigned_job else "_unassigned_"

        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"*{node.node_id}* ({node.gpu_type} {node.gpu_memory_gb}GB){idle_tag}{hot_tag}\n"
                        f"Util: {util_bar} {node.utilization_percent:.0f}%  |  "
                        f"Mem: {mem_bar} {node.memory_used_percent:.0f}%\n"
                        f"Temp: {temp_bar} {node.temperature_celsius}C  |  "
                        f"Power: {node.power_watts}W  |  Job: {job_str}"
                    ),
                },
            }
        )

    return blocks


def format_error_message(error_message: str) -> List[Dict[str, Any]]:
    """Format an error message as Slack blocks."""
    return [{"type": "section", "text": {"type": "mrkdwn", "text": f":x: *Error:* {error_message}"}}]


# --- Helpers ---


def _progress_bar(percent: float, length: int = 10) -> str:
    filled = int(percent / 100 * length)
    return f"`{'█' * filled}{'░' * (length - filled)}`"


def _utilization_bar(percent: float, length: int = 8) -> str:
    filled = int(min(percent, 100) / 100 * length)
    return f"`{'█' * filled}{'░' * (length - filled)}`"


def _utilization_emoji(pct: float) -> str:
    if pct >= 90:
        return ":large_green_circle:"
    if pct >= 70:
        return ":large_yellow_circle:"
    return ":red_circle:"


def _job_status_emoji(status: str) -> str:
    return {
        "running": ":arrow_forward:",
        "completed": ":white_check_mark:",
        "failed": ":x:",
        "pending": ":hourglass_flowing_sand:",
        "oom_killed": ":rotating_light:",
    }.get(status, ":grey_question:")


def _format_eta(est: Optional[datetime]) -> str:
    if not est:
        return ""
    remaining = est - datetime.now()
    secs = remaining.total_seconds()
    if secs <= 0:
        return "  |  ETA: any moment"
    hours = int(secs // 3600)
    minutes = int((secs % 3600) // 60)
    if hours > 0:
        return f"  |  ETA: {hours}h {minutes}m"
    return f"  |  ETA: {minutes}m"


def _toggle(value: bool) -> str:
    return ":white_check_mark: Enabled" if value else ":no_entry_sign: Disabled"


def _temperature_bar(celsius: float, max_temp: int = 100) -> str:
    """Visual bar for temperature (0-max_temp)."""
    pct = min(celsius / max_temp * 100, 100)
    length = 6
    filled = int(pct / 100 * length)
    return f"`{'█' * filled}{'░' * (length - filled)}`"


def _trend_emoji(trend: str) -> str:
    return {"increasing": ":chart_with_upwards_trend:", "decreasing": ":chart_with_downwards_trend:", "stable": ":left_right_arrow:"}.get(
        trend, ""
    )
