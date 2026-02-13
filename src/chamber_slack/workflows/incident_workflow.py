"""Automated incident workflow for Slack.

Flow: alert -> create thread -> assign -> track resolution -> close with summary
"""

import logging
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class IncidentSeverity(str, Enum):
    SEV1 = "sev1"
    SEV2 = "sev2"
    SEV3 = "sev3"
    SEV4 = "sev4"


class IncidentStatus(str, Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATING = "investigating"
    MITIGATING = "mitigating"
    RESOLVED = "resolved"
    CLOSED = "closed"


SEVERITY_EMOJI = {
    IncidentSeverity.SEV1: ":rotating_light:",
    IncidentSeverity.SEV2: ":warning:",
    IncidentSeverity.SEV3: ":large_yellow_circle:",
    IncidentSeverity.SEV4: ":information_source:",
}

STATUS_EMOJI = {
    IncidentStatus.OPEN: ":red_circle:",
    IncidentStatus.ACKNOWLEDGED: ":large_orange_circle:",
    IncidentStatus.INVESTIGATING: ":mag:",
    IncidentStatus.MITIGATING: ":hammer_and_wrench:",
    IncidentStatus.RESOLVED: ":large_green_circle:",
    IncidentStatus.CLOSED: ":white_check_mark:",
}


class Incident(BaseModel):
    """Represents a tracked incident."""

    incident_id: str
    title: str
    severity: IncidentSeverity
    status: IncidentStatus = IncidentStatus.OPEN
    alert_type: str = ""
    cluster: str = ""
    assignee: Optional[str] = None
    channel_id: Optional[str] = None
    thread_ts: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    updates: List[Dict[str, Any]] = Field(default_factory=list)
    resolution_summary: str = ""


class IncidentWorkflow:
    """Manages the full lifecycle of GPU infrastructure incidents in Slack."""

    def __init__(self):
        self._incidents: Dict[str, Incident] = {}

    @property
    def incidents(self) -> Dict[str, Incident]:
        return self._incidents

    def create_incident(
        self,
        incident_id: str,
        title: str,
        severity: IncidentSeverity,
        alert_type: str = "",
        cluster: str = "",
    ) -> Incident:
        """Create a new incident."""
        incident = Incident(
            incident_id=incident_id,
            title=title,
            severity=severity,
            alert_type=alert_type,
            cluster=cluster,
        )
        self._incidents[incident_id] = incident
        logger.info("Incident created: %s [%s] %s", incident_id, severity.value, title)
        return incident

    def get_incident(self, incident_id: str) -> Optional[Incident]:
        return self._incidents.get(incident_id)

    def list_open_incidents(self) -> List[Incident]:
        return [
            inc
            for inc in self._incidents.values()
            if inc.status not in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED)
        ]

    def acknowledge_incident(self, incident_id: str, user: str) -> Optional[Incident]:
        """Acknowledge an incident and assign it."""
        incident = self._incidents.get(incident_id)
        if not incident:
            return None
        incident.status = IncidentStatus.ACKNOWLEDGED
        incident.assignee = user
        incident.acknowledged_at = datetime.now()
        incident.updates.append(
            {
                "timestamp": datetime.now().isoformat(),
                "user": user,
                "action": "acknowledged",
                "message": f"Incident acknowledged by {user}",
            }
        )
        logger.info("Incident %s acknowledged by %s", incident_id, user)
        return incident

    def update_incident_status(
        self, incident_id: str, status: IncidentStatus, user: str, message: str = ""
    ) -> Optional[Incident]:
        """Update incident status with a note."""
        incident = self._incidents.get(incident_id)
        if not incident:
            return None
        incident.status = status
        incident.updates.append(
            {
                "timestamp": datetime.now().isoformat(),
                "user": user,
                "action": f"status_change:{status.value}",
                "message": message or f"Status changed to {status.value}",
            }
        )
        if status == IncidentStatus.RESOLVED:
            incident.resolved_at = datetime.now()
        elif status == IncidentStatus.CLOSED:
            incident.closed_at = datetime.now()
        logger.info("Incident %s -> %s by %s", incident_id, status.value, user)
        return incident

    def resolve_incident(
        self, incident_id: str, user: str, resolution_summary: str
    ) -> Optional[Incident]:
        """Resolve an incident with a summary."""
        incident = self._incidents.get(incident_id)
        if not incident:
            return None
        incident.status = IncidentStatus.RESOLVED
        incident.resolved_at = datetime.now()
        incident.resolution_summary = resolution_summary
        incident.updates.append(
            {
                "timestamp": datetime.now().isoformat(),
                "user": user,
                "action": "resolved",
                "message": resolution_summary,
            }
        )
        logger.info("Incident %s resolved by %s", incident_id, user)
        return incident

    def close_incident(self, incident_id: str, user: str) -> Optional[Incident]:
        """Close a resolved incident."""
        incident = self._incidents.get(incident_id)
        if not incident:
            return None
        incident.status = IncidentStatus.CLOSED
        incident.closed_at = datetime.now()
        incident.updates.append(
            {
                "timestamp": datetime.now().isoformat(),
                "user": user,
                "action": "closed",
                "message": "Incident closed",
            }
        )
        logger.info("Incident %s closed by %s", incident_id, user)
        return incident

    # --- Slack Block Formatters ---

    @staticmethod
    def format_incident_alert(incident: Incident) -> List[Dict[str, Any]]:
        """Format the initial incident alert message for posting to a channel."""
        sev_emoji = SEVERITY_EMOJI.get(incident.severity, ":warning:")
        return [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"Incident: {incident.title}",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"{sev_emoji} *[{incident.severity.value.upper()}]* {incident.title}\n"
                        f"Status: {STATUS_EMOJI.get(incident.status, '')} {incident.status.value}"
                    ),
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Incident ID:*\n`{incident.incident_id}`"},
                    {"type": "mrkdwn", "text": f"*Alert Type:*\n{incident.alert_type or 'N/A'}"},
                    {"type": "mrkdwn", "text": f"*Cluster:*\n{incident.cluster or 'N/A'}"},
                    {"type": "mrkdwn", "text": f"*Assignee:*\n{incident.assignee or '_unassigned_'}"},
                ],
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Acknowledge"},
                        "action_id": f"incident_ack_{incident.incident_id}",
                        "style": "primary",
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Escalate"},
                        "action_id": f"incident_escalate_{incident.incident_id}",
                        "style": "danger",
                    },
                ],
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"Created: {incident.created_at.strftime('%Y-%m-%d %H:%M:%S')}  |  Chamber Incident Workflow",
                    }
                ],
            },
        ]

    @staticmethod
    def format_status_update(incident: Incident, message: str = "") -> List[Dict[str, Any]]:
        """Format a status update message for the incident thread."""
        status_emoji = STATUS_EMOJI.get(incident.status, "")
        sev_emoji = SEVERITY_EMOJI.get(incident.severity, "")
        text = (
            f"{status_emoji} *Status Update: {incident.status.value.upper()}*\n"
            f"{sev_emoji} {incident.title}"
        )
        if message:
            text += f"\n\n{message}"
        if incident.assignee:
            text += f"\n\nAssigned to: <@{incident.assignee}>"

        return [
            {"type": "section", "text": {"type": "mrkdwn", "text": text}},
            {
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
                ],
            },
        ]

    @staticmethod
    def format_resolution_summary(incident: Incident) -> List[Dict[str, Any]]:
        """Format the resolution summary for closing the incident thread."""
        duration = ""
        if incident.resolved_at and incident.created_at:
            delta = incident.resolved_at - incident.created_at
            hours = int(delta.total_seconds() // 3600)
            minutes = int((delta.total_seconds() % 3600) // 60)
            duration = f"{hours}h {minutes}m" if hours else f"{minutes}m"

        time_to_ack = ""
        if incident.acknowledged_at and incident.created_at:
            delta = incident.acknowledged_at - incident.created_at
            ack_min = int(delta.total_seconds() // 60)
            time_to_ack = f"{ack_min}m"

        blocks: List[Dict[str, Any]] = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "Incident Resolved", "emoji": True},
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f":white_check_mark: *{incident.title}* has been resolved.\n\n"
                        f"*Resolution:* {incident.resolution_summary or 'No summary provided'}"
                    ),
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Severity:*\n{incident.severity.value.upper()}"},
                    {"type": "mrkdwn", "text": f"*Duration:*\n{duration or 'N/A'}"},
                    {"type": "mrkdwn", "text": f"*Time to Ack:*\n{time_to_ack or 'N/A'}"},
                    {"type": "mrkdwn", "text": f"*Resolved by:*\n{incident.assignee or 'N/A'}"},
                ],
            },
        ]

        if incident.updates:
            timeline_lines = []
            for update in incident.updates[-5:]:
                ts = update.get("timestamp", "")[:16]
                action = update.get("action", "")
                msg = update.get("message", "")
                timeline_lines.append(f"`{ts}` {action}: {msg}")

            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "*Timeline:*\n" + "\n".join(timeline_lines),
                    },
                }
            )

        blocks.append(
            {
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": "Chamber Incident Workflow  |  usechamber.io"},
                ],
            }
        )

        return blocks

    @staticmethod
    def format_open_incidents_list(incidents: List[Incident]) -> List[Dict[str, Any]]:
        """Format a list of open incidents."""
        blocks: List[Dict[str, Any]] = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "Open Incidents", "emoji": True},
            },
        ]

        if not incidents:
            blocks.append(
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": ":white_check_mark: No open incidents."},
                }
            )
            return blocks

        blocks.append(
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*{len(incidents)} open incident(s):*"},
            }
        )
        blocks.append({"type": "divider"})

        for inc in incidents:
            sev_emoji = SEVERITY_EMOJI.get(inc.severity, "")
            status_emoji = STATUS_EMOJI.get(inc.status, "")
            assignee = f"<@{inc.assignee}>" if inc.assignee else "_unassigned_"

            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": (
                            f"{sev_emoji} *{inc.title}*  |  `{inc.incident_id}`\n"
                            f"{status_emoji} {inc.status.value}  |  Assigned: {assignee}  |  "
                            f"Cluster: {inc.cluster or 'N/A'}"
                        ),
                    },
                }
            )

        return blocks
