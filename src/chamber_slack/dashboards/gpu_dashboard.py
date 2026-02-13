"""GPU utilization dashboard with Block Kit emoji bar charts.

Generates a rich Slack message showing GPU utilization across clusters
using emoji block characters for visual bar charts.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List

from ..chamber_client import ChamberClient, CostMetrics, GPUUtilization

logger = logging.getLogger(__name__)

# Bar chart characters
BAR_FULL = "\u2588"   # █
BAR_EMPTY = "\u2591"  # ░
BAR_GREEN = ":large_green_square:"
BAR_YELLOW = ":large_yellow_square:"
BAR_RED = ":red_square:"
BAR_WHITE = ":white_large_square:"


def _emoji_bar(percent: float, length: int = 10) -> str:
    """Build an emoji-block bar chart segment."""
    filled = int(min(percent, 100) / 100 * length)
    empty = length - filled

    if percent >= 90:
        fill_emoji = BAR_GREEN
    elif percent >= 70:
        fill_emoji = BAR_YELLOW
    else:
        fill_emoji = BAR_RED

    return fill_emoji * filled + BAR_WHITE * empty


def _ascii_bar(percent: float, length: int = 20) -> str:
    """Build a compact ASCII bar for inline use."""
    filled = int(min(percent, 100) / 100 * length)
    return f"`{BAR_FULL * filled}{BAR_EMPTY * (length - filled)}` {percent:.1f}%"


def _sparkline(values: List[float], length: int = 8) -> str:
    """Build a simple sparkline from a list of values."""
    if not values:
        return ""
    chars = " _.-~*^"
    min_v = min(values)
    max_v = max(values)
    rng = max_v - min_v if max_v != min_v else 1
    recent = values[-length:]
    return "`" + "".join(chars[int((v - min_v) / rng * (len(chars) - 1))] for v in recent) + "`"


def build_cluster_utilization_chart(clusters: List[GPUUtilization]) -> List[Dict[str, Any]]:
    """Build per-cluster utilization bar chart blocks."""
    blocks: List[Dict[str, Any]] = []

    for cluster in clusters:
        pct = cluster.utilization_percent
        bar = _emoji_bar(pct, length=10)
        alloc_pct = (cluster.allocated_gpus / cluster.total_gpus * 100) if cluster.total_gpus else 0
        alloc_bar = _ascii_bar(alloc_pct, length=15)

        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"*{cluster.cluster_name}* ({cluster.gpu_type})\n"
                        f"Utilization: {bar} {pct:.1f}%\n"
                        f"Allocation:  {alloc_bar}\n"
                        f"GPUs: {cluster.utilized_gpus} active / "
                        f"{cluster.allocated_gpus} alloc / {cluster.total_gpus} total"
                        + (f"  |  :warning: {cluster.idle_gpus} idle" if cluster.idle_gpus else "")
                    ),
                },
            }
        )

    return blocks


def build_fleet_summary_blocks(clusters: List[GPUUtilization]) -> List[Dict[str, Any]]:
    """Build fleet-wide summary with aggregate metrics."""
    total_gpus = sum(c.total_gpus for c in clusters)
    total_alloc = sum(c.allocated_gpus for c in clusters)
    total_util = sum(c.utilized_gpus for c in clusters)
    total_idle = sum(c.idle_gpus for c in clusters)
    avg_util = (total_util / total_alloc * 100) if total_alloc > 0 else 0
    alloc_pct = (total_alloc / total_gpus * 100) if total_gpus > 0 else 0

    return [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*Fleet Summary*"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Total GPUs:*\n{total_gpus}"},
                {"type": "mrkdwn", "text": f"*Allocated:*\n{total_alloc} ({alloc_pct:.0f}%)"},
                {"type": "mrkdwn", "text": f"*Utilized:*\n{total_util} ({avg_util:.1f}%)"},
                {"type": "mrkdwn", "text": f"*Idle:*\n{total_idle}" + (" :warning:" if total_idle > 5 else "")},
            ],
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"Fleet utilization: {_emoji_bar(avg_util, length=15)} {avg_util:.1f}%",
            },
        },
    ]


def build_gpu_type_breakdown(clusters: List[GPUUtilization]) -> List[Dict[str, Any]]:
    """Build a breakdown chart by GPU type."""
    by_type: Dict[str, Dict[str, int]] = {}
    for c in clusters:
        entry = by_type.setdefault(c.gpu_type, {"total": 0, "utilized": 0, "idle": 0})
        entry["total"] += c.total_gpus
        entry["utilized"] += c.utilized_gpus
        entry["idle"] += c.idle_gpus

    lines = []
    for gpu_type, stats in sorted(by_type.items()):
        pct = (stats["utilized"] / stats["total"] * 100) if stats["total"] else 0
        bar = _ascii_bar(pct, length=12)
        lines.append(f"*{gpu_type}:* {bar}  ({stats['utilized']}/{stats['total']} GPUs)")

    return [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*GPU Type Breakdown*\n" + "\n".join(lines)},
        }
    ]


def build_cost_mini_chart(cost: CostMetrics) -> List[Dict[str, Any]]:
    """Build a compact cost summary for the dashboard."""
    pct = cost.budget_used_percent
    bar = _emoji_bar(pct, length=10)

    status = ":large_green_circle:" if pct < 80 else (":large_yellow_circle:" if pct < 90 else ":red_circle:")

    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"*Cost Overview* {status}\n"
                    f"Budget: {bar} {pct:.1f}%\n"
                    f"${cost.current_spend:,.0f} / ${cost.budget:,.0f}  |  "
                    f"Forecast: ${cost.forecast_month_end:,.0f}  |  "
                    f"${cost.daily_spend:,.0f}/day"
                ),
            },
        }
    ]


class GPUDashboardGenerator:
    """Generates full GPU dashboard Slack messages."""

    def __init__(self, chamber_client: ChamberClient):
        self.client = chamber_client

    async def generate(self) -> List[Dict[str, Any]]:
        """Generate the complete GPU dashboard blocks."""
        clusters = await self.client.get_cluster_status()
        cost = await self.client.get_cost_metrics()

        blocks: List[Dict[str, Any]] = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "Chamber GPU Dashboard", "emoji": True},
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"Updated: {datetime.now().strftime('%Y-%m-%d %H:%M UTC')}  |  Powered by Chamber",
                    }
                ],
            },
            {"type": "divider"},
        ]

        # Fleet summary with emoji bar
        blocks.extend(build_fleet_summary_blocks(clusters))
        blocks.append({"type": "divider"})

        # Per-cluster bar charts
        blocks.extend(build_cluster_utilization_chart(clusters))
        blocks.append({"type": "divider"})

        # GPU type breakdown
        blocks.extend(build_gpu_type_breakdown(clusters))
        blocks.append({"type": "divider"})

        # Cost mini chart
        blocks.extend(build_cost_mini_chart(cost))

        # Footer
        blocks.append({"type": "divider"})
        blocks.append(
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "Chamber GPU Dashboard  |  usechamber.io  |  `/chamber-status detail` for more",
                    }
                ],
            }
        )

        return blocks

    async def generate_for_cluster(self, cluster_name: str) -> List[Dict[str, Any]]:
        """Generate dashboard for a specific cluster."""
        clusters = await self.client.get_cluster_status()
        matched = [c for c in clusters if cluster_name.lower() in c.cluster_name.lower()]

        if not matched:
            return [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f":x: No cluster matching `{cluster_name}`",
                    },
                }
            ]

        blocks: List[Dict[str, Any]] = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"Dashboard: {matched[0].cluster_name}",
                    "emoji": True,
                },
            },
            {"type": "divider"},
        ]
        blocks.extend(build_cluster_utilization_chart(matched))
        return blocks
