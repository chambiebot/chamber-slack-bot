"""PagerDuty integration for critical GPU alerts.

Triggers PagerDuty incidents for critical alerts like:
  - GPU thermal throttling (sustained)
  - NVLink errors above threshold
  - Multiple OOM kills
  - Training jobs stalled on critical path
  - Cluster health degraded
"""

import hashlib
import logging
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class PagerDutySeverity(str, Enum):
    CRITICAL = "critical"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class PagerDutyEvent(BaseModel):
    """Represents a PagerDuty event to be sent."""

    routing_key: str
    event_action: str  # trigger, acknowledge, resolve
    dedup_key: str
    summary: str
    severity: PagerDutySeverity
    source: str = "chamber-slack-bot"
    component: str = ""
    group: str = ""
    custom_details: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.now)


class PagerDutyIncident(BaseModel):
    """Tracks a triggered PagerDuty incident locally."""

    dedup_key: str
    summary: str
    severity: PagerDutySeverity
    status: str = "triggered"  # triggered, acknowledged, resolved
    triggered_at: datetime = Field(default_factory=datetime.now)
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    cluster: str = ""
    alert_type: str = ""


# Mapping from Chamber alert types to PagerDuty severity
ALERT_SEVERITY_MAP: Dict[str, PagerDutySeverity] = {
    "thermal_throttle": PagerDutySeverity.ERROR,
    "nvlink_error": PagerDutySeverity.ERROR,
    "oom": PagerDutySeverity.ERROR,
    "training_stalled": PagerDutySeverity.WARNING,
    "cluster_degraded": PagerDutySeverity.CRITICAL,
    "gpu_idle": PagerDutySeverity.WARNING,
    "cost_critical": PagerDutySeverity.WARNING,
}

# Alert types that should trigger PagerDuty
PAGERDUTY_ALERT_TYPES = {
    "thermal_throttle",
    "nvlink_error",
    "oom",
    "training_stalled",
    "cluster_degraded",
}


def generate_dedup_key(alert_type: str, cluster: str, extra: str = "") -> str:
    """Generate a dedup key for PagerDuty to prevent duplicate incidents."""
    raw = f"{alert_type}:{cluster}:{extra}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


class PagerDutyClient:
    """Client for PagerDuty Events API v2.

    Currently operates in mock mode for development. Replace _send_event
    with real HTTP calls to events.pagerduty.com when deploying.
    """

    def __init__(self, routing_key: str = "", enabled: bool = True):
        self.routing_key = routing_key
        self.enabled = enabled
        self._incidents: Dict[str, PagerDutyIncident] = {}
        self._event_log: List[PagerDutyEvent] = []

    @property
    def incidents(self) -> Dict[str, PagerDutyIncident]:
        return self._incidents

    @property
    def event_log(self) -> List[PagerDutyEvent]:
        return self._event_log

    def should_page(self, alert_type: str, severity: str = "") -> bool:
        """Determine if an alert should trigger a PagerDuty incident."""
        if not self.enabled:
            return False
        if alert_type in PAGERDUTY_ALERT_TYPES:
            return True
        if severity == "critical":
            return True
        return False

    def trigger(
        self,
        alert_type: str,
        summary: str,
        cluster: str = "",
        details: Optional[Dict[str, Any]] = None,
        dedup_extra: str = "",
    ) -> Optional[PagerDutyEvent]:
        """Trigger a new PagerDuty incident."""
        if not self.enabled:
            logger.debug("PagerDuty disabled, skipping trigger for %s", alert_type)
            return None

        severity = ALERT_SEVERITY_MAP.get(alert_type, PagerDutySeverity.WARNING)
        dedup_key = generate_dedup_key(alert_type, cluster, dedup_extra)

        # Don't re-trigger if incident already open
        existing = self._incidents.get(dedup_key)
        if existing and existing.status != "resolved":
            logger.debug("Incident already open for dedup_key=%s", dedup_key)
            return None

        event = PagerDutyEvent(
            routing_key=self.routing_key,
            event_action="trigger",
            dedup_key=dedup_key,
            summary=summary,
            severity=severity,
            component=alert_type,
            group=cluster,
            custom_details=details or {},
        )

        self._send_event(event)

        self._incidents[dedup_key] = PagerDutyIncident(
            dedup_key=dedup_key,
            summary=summary,
            severity=severity,
            cluster=cluster,
            alert_type=alert_type,
        )

        logger.info("PagerDuty triggered: [%s] %s (cluster=%s)", severity.value, summary, cluster)
        return event

    def acknowledge(self, dedup_key: str) -> Optional[PagerDutyEvent]:
        """Acknowledge a PagerDuty incident."""
        incident = self._incidents.get(dedup_key)
        if not incident or incident.status != "triggered":
            return None

        event = PagerDutyEvent(
            routing_key=self.routing_key,
            event_action="acknowledge",
            dedup_key=dedup_key,
            summary=f"Acknowledged: {incident.summary}",
            severity=incident.severity,
        )

        self._send_event(event)
        incident.status = "acknowledged"
        incident.acknowledged_at = datetime.now()
        logger.info("PagerDuty acknowledged: %s", dedup_key)
        return event

    def resolve(self, dedup_key: str) -> Optional[PagerDutyEvent]:
        """Resolve a PagerDuty incident."""
        incident = self._incidents.get(dedup_key)
        if not incident or incident.status == "resolved":
            return None

        event = PagerDutyEvent(
            routing_key=self.routing_key,
            event_action="resolve",
            dedup_key=dedup_key,
            summary=f"Resolved: {incident.summary}",
            severity=incident.severity,
        )

        self._send_event(event)
        incident.status = "resolved"
        incident.resolved_at = datetime.now()
        logger.info("PagerDuty resolved: %s", dedup_key)
        return event

    def get_open_incidents(self) -> List[PagerDutyIncident]:
        """List incidents that are not resolved."""
        return [inc for inc in self._incidents.values() if inc.status != "resolved"]

    def trigger_from_alert(self, alert_type: str, alert_message: str, alert_details: Dict[str, Any]) -> Optional[PagerDutyEvent]:
        """Convenience: trigger from a Chamber alert dict."""
        if not self.should_page(alert_type):
            return None

        cluster = alert_details.get("cluster", "")
        node = alert_details.get("node_id", alert_details.get("node", ""))
        dedup_extra = node or alert_details.get("job_id", "")

        return self.trigger(
            alert_type=alert_type,
            summary=f"[Chamber] {alert_message}",
            cluster=cluster,
            details=alert_details,
            dedup_extra=dedup_extra,
        )

    def format_incident_blocks(self, dedup_key: str) -> List[Dict[str, Any]]:
        """Format a PagerDuty incident as Slack blocks."""
        incident = self._incidents.get(dedup_key)
        if not incident:
            return [
                {"type": "section", "text": {"type": "mrkdwn", "text": ":x: Incident not found"}}
            ]

        status_emoji = {
            "triggered": ":rotating_light:",
            "acknowledged": ":large_yellow_circle:",
            "resolved": ":large_green_circle:",
        }.get(incident.status, ":grey_question:")

        sev_emoji = {
            PagerDutySeverity.CRITICAL: ":rotating_light:",
            PagerDutySeverity.ERROR: ":red_circle:",
            PagerDutySeverity.WARNING: ":warning:",
            PagerDutySeverity.INFO: ":information_source:",
        }.get(incident.severity, "")

        return [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"{sev_emoji} *PagerDuty Incident*\n"
                        f"{status_emoji} Status: {incident.status}\n"
                        f"{incident.summary}"
                    ),
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Severity:*\n{incident.severity.value}"},
                    {"type": "mrkdwn", "text": f"*Cluster:*\n{incident.cluster or 'N/A'}"},
                    {"type": "mrkdwn", "text": f"*Alert Type:*\n{incident.alert_type}"},
                    {
                        "type": "mrkdwn",
                        "text": f"*Triggered:*\n{incident.triggered_at.strftime('%H:%M:%S')}",
                    },
                ],
            },
        ]

    def _send_event(self, event: PagerDutyEvent) -> None:
        """Send event to PagerDuty. Currently mock — replace with real HTTP call."""
        self._event_log.append(event)
        logger.debug("PagerDuty event [%s]: %s", event.event_action, event.summary)
