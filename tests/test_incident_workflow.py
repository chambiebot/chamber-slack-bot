"""Tests for incident workflow."""

import pytest
from datetime import datetime, timedelta

from chamber_slack.workflows.incident_workflow import (
    Incident,
    IncidentSeverity,
    IncidentStatus,
    IncidentWorkflow,
    SEVERITY_EMOJI,
    STATUS_EMOJI,
)


# --- Enums ---


class TestEnums:
    def test_severity_values(self):
        assert IncidentSeverity.SEV1 == "sev1"
        assert IncidentSeverity.SEV4 == "sev4"

    def test_status_values(self):
        assert IncidentStatus.OPEN == "open"
        assert IncidentStatus.CLOSED == "closed"

    def test_severity_emoji_map(self):
        assert IncidentSeverity.SEV1 in SEVERITY_EMOJI
        assert IncidentSeverity.SEV4 in SEVERITY_EMOJI

    def test_status_emoji_map(self):
        assert IncidentStatus.OPEN in STATUS_EMOJI
        assert IncidentStatus.CLOSED in STATUS_EMOJI


# --- Incident Model ---


class TestIncidentModel:
    def test_default_status_is_open(self):
        inc = Incident(incident_id="INC001", title="Test", severity=IncidentSeverity.SEV2)
        assert inc.status == IncidentStatus.OPEN

    def test_default_fields(self):
        inc = Incident(incident_id="INC001", title="Test", severity=IncidentSeverity.SEV3)
        assert inc.assignee is None
        assert inc.updates == []
        assert inc.resolution_summary == ""


# --- IncidentWorkflow ---


@pytest.fixture
def workflow():
    return IncidentWorkflow()


class TestCreateIncident:
    def test_creates_and_stores(self, workflow):
        inc = workflow.create_incident("INC001", "GPU down", IncidentSeverity.SEV1, alert_type="thermal", cluster="prod")
        assert inc.incident_id == "INC001"
        assert inc.severity == IncidentSeverity.SEV1
        assert inc.cluster == "prod"
        assert "INC001" in workflow.incidents

    def test_multiple_incidents(self, workflow):
        workflow.create_incident("INC001", "Issue A", IncidentSeverity.SEV1)
        workflow.create_incident("INC002", "Issue B", IncidentSeverity.SEV2)
        assert len(workflow.incidents) == 2


class TestGetIncident:
    def test_returns_incident(self, workflow):
        workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        assert workflow.get_incident("INC001") is not None

    def test_returns_none_for_missing(self, workflow):
        assert workflow.get_incident("NOPE") is None


class TestAcknowledgeIncident:
    def test_acknowledge(self, workflow):
        workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        result = workflow.acknowledge_incident("INC001", "U001")
        assert result is not None
        assert result.status == IncidentStatus.ACKNOWLEDGED
        assert result.assignee == "U001"
        assert result.acknowledged_at is not None
        assert len(result.updates) == 1

    def test_acknowledge_missing(self, workflow):
        assert workflow.acknowledge_incident("NOPE", "U001") is None


class TestUpdateIncidentStatus:
    def test_update_to_investigating(self, workflow):
        workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        result = workflow.update_incident_status("INC001", IncidentStatus.INVESTIGATING, "U001", "Looking into it")
        assert result.status == IncidentStatus.INVESTIGATING
        assert len(result.updates) == 1
        assert "Looking into it" in result.updates[0]["message"]

    def test_update_to_resolved_sets_timestamp(self, workflow):
        workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        result = workflow.update_incident_status("INC001", IncidentStatus.RESOLVED, "U001")
        assert result.resolved_at is not None

    def test_update_to_closed_sets_timestamp(self, workflow):
        workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        result = workflow.update_incident_status("INC001", IncidentStatus.CLOSED, "U001")
        assert result.closed_at is not None

    def test_update_missing(self, workflow):
        assert workflow.update_incident_status("NOPE", IncidentStatus.INVESTIGATING, "U001") is None


class TestResolveIncident:
    def test_resolve(self, workflow):
        workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        result = workflow.resolve_incident("INC001", "U001", "Fixed the GPU")
        assert result.status == IncidentStatus.RESOLVED
        assert result.resolution_summary == "Fixed the GPU"
        assert result.resolved_at is not None

    def test_resolve_missing(self, workflow):
        assert workflow.resolve_incident("NOPE", "U001", "summary") is None


class TestCloseIncident:
    def test_close(self, workflow):
        workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        workflow.resolve_incident("INC001", "U001", "Fixed")
        result = workflow.close_incident("INC001", "U001")
        assert result.status == IncidentStatus.CLOSED
        assert result.closed_at is not None

    def test_close_missing(self, workflow):
        assert workflow.close_incident("NOPE", "U001") is None


class TestListOpenIncidents:
    def test_all_open(self, workflow):
        workflow.create_incident("INC001", "A", IncidentSeverity.SEV1)
        workflow.create_incident("INC002", "B", IncidentSeverity.SEV2)
        assert len(workflow.list_open_incidents()) == 2

    def test_excludes_resolved(self, workflow):
        workflow.create_incident("INC001", "A", IncidentSeverity.SEV1)
        workflow.create_incident("INC002", "B", IncidentSeverity.SEV2)
        workflow.resolve_incident("INC001", "U001", "Done")
        open_list = workflow.list_open_incidents()
        assert len(open_list) == 1
        assert open_list[0].incident_id == "INC002"

    def test_excludes_closed(self, workflow):
        workflow.create_incident("INC001", "A", IncidentSeverity.SEV1)
        workflow.close_incident("INC001", "U001")
        assert len(workflow.list_open_incidents()) == 0

    def test_empty(self, workflow):
        assert workflow.list_open_incidents() == []


# --- Full Lifecycle ---


class TestFullLifecycle:
    def test_alert_to_close(self, workflow):
        inc = workflow.create_incident("INC001", "H100 thermal throttle", IncidentSeverity.SEV1, cluster="prod-us-west-2")
        assert inc.status == IncidentStatus.OPEN

        workflow.acknowledge_incident("INC001", "U001")
        assert workflow.get_incident("INC001").status == IncidentStatus.ACKNOWLEDGED

        workflow.update_incident_status("INC001", IncidentStatus.INVESTIGATING, "U001", "Checking cooling")
        assert workflow.get_incident("INC001").status == IncidentStatus.INVESTIGATING

        workflow.update_incident_status("INC001", IncidentStatus.MITIGATING, "U001", "Reduced clock speed")
        assert workflow.get_incident("INC001").status == IncidentStatus.MITIGATING

        workflow.resolve_incident("INC001", "U001", "Replaced thermal paste, temps normal")
        inc = workflow.get_incident("INC001")
        assert inc.status == IncidentStatus.RESOLVED
        assert len(inc.updates) == 4

        workflow.close_incident("INC001", "U001")
        assert workflow.get_incident("INC001").status == IncidentStatus.CLOSED
        assert len(workflow.list_open_incidents()) == 0


# --- Formatters ---


class TestFormatIncidentAlert:
    def test_returns_blocks(self, workflow):
        inc = workflow.create_incident("INC001", "GPU Overheating", IncidentSeverity.SEV1, cluster="prod")
        blocks = IncidentWorkflow.format_incident_alert(inc)
        assert isinstance(blocks, list)
        assert len(blocks) >= 4

    def test_has_header(self, workflow):
        inc = workflow.create_incident("INC001", "GPU Overheating", IncidentSeverity.SEV1)
        blocks = IncidentWorkflow.format_incident_alert(inc)
        assert blocks[0]["type"] == "header"
        assert "GPU Overheating" in blocks[0]["text"]["text"]

    def test_has_action_buttons(self, workflow):
        inc = workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        blocks = IncidentWorkflow.format_incident_alert(inc)
        action_block = next(b for b in blocks if b["type"] == "actions")
        assert len(action_block["elements"]) == 2

    def test_severity_emoji(self, workflow):
        inc = workflow.create_incident("INC001", "Test", IncidentSeverity.SEV1)
        blocks = IncidentWorkflow.format_incident_alert(inc)
        text = blocks[1]["text"]["text"]
        assert ":rotating_light:" in text


class TestFormatStatusUpdate:
    def test_includes_status(self, workflow):
        inc = workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        workflow.acknowledge_incident("INC001", "U001")
        blocks = IncidentWorkflow.format_status_update(inc, "Working on it")
        text = blocks[0]["text"]["text"]
        assert "ACKNOWLEDGED" in text
        assert "Working on it" in text

    def test_includes_assignee(self, workflow):
        inc = workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        workflow.acknowledge_incident("INC001", "U001")
        blocks = IncidentWorkflow.format_status_update(inc)
        assert "<@U001>" in blocks[0]["text"]["text"]


class TestFormatResolutionSummary:
    def test_resolved_incident(self, workflow):
        inc = workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        workflow.acknowledge_incident("INC001", "U001")
        workflow.resolve_incident("INC001", "U001", "Rebooted the node")
        blocks = IncidentWorkflow.format_resolution_summary(inc)
        assert blocks[0]["type"] == "header"
        assert "Resolved" in blocks[0]["text"]["text"]
        text = blocks[1]["text"]["text"]
        assert "Rebooted the node" in text

    def test_has_severity_field(self, workflow):
        inc = workflow.create_incident("INC001", "Test", IncidentSeverity.SEV1)
        workflow.resolve_incident("INC001", "U001", "Fixed")
        blocks = IncidentWorkflow.format_resolution_summary(inc)
        fields_block = next(b for b in blocks if "fields" in b)
        field_texts = [f["text"] for f in fields_block["fields"]]
        assert any("SEV1" in t for t in field_texts)

    def test_has_timeline(self, workflow):
        inc = workflow.create_incident("INC001", "Test", IncidentSeverity.SEV2)
        workflow.acknowledge_incident("INC001", "U001")
        workflow.resolve_incident("INC001", "U001", "Fixed")
        blocks = IncidentWorkflow.format_resolution_summary(inc)
        timeline_block = next((b for b in blocks if "Timeline" in b.get("text", {}).get("text", "")), None)
        assert timeline_block is not None


class TestFormatOpenIncidentsList:
    def test_no_incidents(self, workflow):
        blocks = IncidentWorkflow.format_open_incidents_list([])
        assert any(":white_check_mark:" in b.get("text", {}).get("text", "") for b in blocks)

    def test_with_incidents(self, workflow):
        inc1 = workflow.create_incident("INC001", "Issue A", IncidentSeverity.SEV1, cluster="prod")
        inc2 = workflow.create_incident("INC002", "Issue B", IncidentSeverity.SEV3, cluster="dev")
        blocks = IncidentWorkflow.format_open_incidents_list([inc1, inc2])
        assert len(blocks) >= 4  # header + count + divider + 2 incidents
        texts = " ".join(b.get("text", {}).get("text", "") for b in blocks if "text" in b)
        assert "Issue A" in texts
        assert "Issue B" in texts
