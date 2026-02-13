"""Tests for PagerDuty integration."""

import pytest

from chamber_slack.integrations.pagerduty import (
    ALERT_SEVERITY_MAP,
    PAGERDUTY_ALERT_TYPES,
    PagerDutyClient,
    PagerDutyEvent,
    PagerDutyIncident,
    PagerDutySeverity,
    generate_dedup_key,
)


# --- Models ---


class TestPagerDutySeverity:
    def test_values(self):
        assert PagerDutySeverity.CRITICAL == "critical"
        assert PagerDutySeverity.ERROR == "error"
        assert PagerDutySeverity.WARNING == "warning"
        assert PagerDutySeverity.INFO == "info"


class TestPagerDutyEvent:
    def test_create(self):
        event = PagerDutyEvent(
            routing_key="test-key",
            event_action="trigger",
            dedup_key="abc123",
            summary="Test event",
            severity=PagerDutySeverity.WARNING,
        )
        assert event.event_action == "trigger"
        assert event.source == "chamber-slack-bot"

    def test_custom_details(self):
        event = PagerDutyEvent(
            routing_key="key",
            event_action="trigger",
            dedup_key="abc",
            summary="Test",
            severity=PagerDutySeverity.INFO,
            custom_details={"foo": "bar"},
        )
        assert event.custom_details["foo"] == "bar"


class TestPagerDutyIncident:
    def test_default_status(self):
        inc = PagerDutyIncident(
            dedup_key="abc",
            summary="Test",
            severity=PagerDutySeverity.WARNING,
        )
        assert inc.status == "triggered"
        assert inc.acknowledged_at is None
        assert inc.resolved_at is None


# --- Constants ---


class TestConstants:
    def test_alert_severity_map(self):
        assert "thermal_throttle" in ALERT_SEVERITY_MAP
        assert "oom" in ALERT_SEVERITY_MAP
        assert ALERT_SEVERITY_MAP["cluster_degraded"] == PagerDutySeverity.CRITICAL

    def test_pagerduty_alert_types(self):
        assert "thermal_throttle" in PAGERDUTY_ALERT_TYPES
        assert "nvlink_error" in PAGERDUTY_ALERT_TYPES
        assert "oom" in PAGERDUTY_ALERT_TYPES


# --- Dedup Key ---


class TestGenerateDedupKey:
    def test_deterministic(self):
        key1 = generate_dedup_key("oom", "prod", "node-01")
        key2 = generate_dedup_key("oom", "prod", "node-01")
        assert key1 == key2

    def test_different_inputs(self):
        key1 = generate_dedup_key("oom", "prod", "node-01")
        key2 = generate_dedup_key("oom", "prod", "node-02")
        assert key1 != key2

    def test_length(self):
        key = generate_dedup_key("thermal", "cluster", "extra")
        assert len(key) == 32


# --- PagerDutyClient ---


@pytest.fixture
def pd_client():
    return PagerDutyClient(routing_key="test-routing-key", enabled=True)


@pytest.fixture
def pd_disabled():
    return PagerDutyClient(routing_key="key", enabled=False)


class TestShouldPage:
    def test_enabled_thermal(self, pd_client):
        assert pd_client.should_page("thermal_throttle") is True

    def test_enabled_oom(self, pd_client):
        assert pd_client.should_page("oom") is True

    def test_critical_severity(self, pd_client):
        assert pd_client.should_page("unknown_type", severity="critical") is True

    def test_non_matching_type(self, pd_client):
        assert pd_client.should_page("cost_warning") is False

    def test_disabled_client(self, pd_disabled):
        assert pd_disabled.should_page("thermal_throttle") is False


class TestTrigger:
    def test_trigger_creates_event(self, pd_client):
        event = pd_client.trigger("thermal_throttle", "GPU overheating", cluster="prod")
        assert event is not None
        assert event.event_action == "trigger"
        assert event.severity == PagerDutySeverity.ERROR
        assert len(pd_client.event_log) == 1

    def test_trigger_stores_incident(self, pd_client):
        pd_client.trigger("oom", "OOM kill detected", cluster="train")
        assert len(pd_client.incidents) == 1

    def test_trigger_disabled(self, pd_disabled):
        event = pd_disabled.trigger("oom", "OOM", cluster="prod")
        assert event is None
        assert len(pd_disabled.event_log) == 0

    def test_no_duplicate_trigger(self, pd_client):
        pd_client.trigger("oom", "OOM on node-01", cluster="prod", dedup_extra="node-01")
        event2 = pd_client.trigger("oom", "OOM on node-01", cluster="prod", dedup_extra="node-01")
        assert event2 is None
        assert len(pd_client.event_log) == 1

    def test_different_dedup_key_allows_trigger(self, pd_client):
        pd_client.trigger("oom", "OOM on node-01", cluster="prod", dedup_extra="node-01")
        event2 = pd_client.trigger("oom", "OOM on node-02", cluster="prod", dedup_extra="node-02")
        assert event2 is not None
        assert len(pd_client.event_log) == 2

    def test_trigger_with_details(self, pd_client):
        event = pd_client.trigger(
            "thermal_throttle",
            "GPU hot",
            cluster="prod",
            details={"temp": 92, "node": "node-03"},
        )
        assert event.custom_details["temp"] == 92


class TestAcknowledge:
    def test_acknowledge_triggered(self, pd_client):
        pd_client.trigger("oom", "OOM", cluster="prod", dedup_extra="node-01")
        dedup_key = list(pd_client.incidents.keys())[0]
        event = pd_client.acknowledge(dedup_key)
        assert event is not None
        assert event.event_action == "acknowledge"
        assert pd_client.incidents[dedup_key].status == "acknowledged"
        assert pd_client.incidents[dedup_key].acknowledged_at is not None

    def test_acknowledge_missing(self, pd_client):
        assert pd_client.acknowledge("nonexistent") is None

    def test_acknowledge_already_acknowledged(self, pd_client):
        pd_client.trigger("oom", "OOM", cluster="prod", dedup_extra="x")
        dedup_key = list(pd_client.incidents.keys())[0]
        pd_client.acknowledge(dedup_key)
        event2 = pd_client.acknowledge(dedup_key)
        assert event2 is None


class TestResolve:
    def test_resolve_triggered(self, pd_client):
        pd_client.trigger("oom", "OOM", cluster="prod", dedup_extra="y")
        dedup_key = list(pd_client.incidents.keys())[0]
        event = pd_client.resolve(dedup_key)
        assert event is not None
        assert event.event_action == "resolve"
        assert pd_client.incidents[dedup_key].status == "resolved"
        assert pd_client.incidents[dedup_key].resolved_at is not None

    def test_resolve_acknowledged(self, pd_client):
        pd_client.trigger("oom", "OOM", cluster="prod", dedup_extra="z")
        dedup_key = list(pd_client.incidents.keys())[0]
        pd_client.acknowledge(dedup_key)
        event = pd_client.resolve(dedup_key)
        assert event is not None

    def test_resolve_already_resolved(self, pd_client):
        pd_client.trigger("oom", "OOM", cluster="prod", dedup_extra="w")
        dedup_key = list(pd_client.incidents.keys())[0]
        pd_client.resolve(dedup_key)
        event2 = pd_client.resolve(dedup_key)
        assert event2 is None

    def test_resolve_missing(self, pd_client):
        assert pd_client.resolve("nonexistent") is None


class TestGetOpenIncidents:
    def test_all_open(self, pd_client):
        pd_client.trigger("oom", "A", cluster="a", dedup_extra="1")
        pd_client.trigger("thermal_throttle", "B", cluster="b", dedup_extra="2")
        assert len(pd_client.get_open_incidents()) == 2

    def test_excludes_resolved(self, pd_client):
        pd_client.trigger("oom", "A", cluster="a", dedup_extra="1")
        dedup_key = list(pd_client.incidents.keys())[0]
        pd_client.resolve(dedup_key)
        assert len(pd_client.get_open_incidents()) == 0

    def test_empty(self, pd_client):
        assert pd_client.get_open_incidents() == []


class TestTriggerFromAlert:
    def test_matching_alert(self, pd_client):
        event = pd_client.trigger_from_alert(
            "thermal_throttle",
            "GPU temp 92C",
            {"cluster": "prod", "node_id": "node-03", "temp": 92},
        )
        assert event is not None
        assert "Chamber" in event.summary

    def test_non_matching_alert(self, pd_client):
        event = pd_client.trigger_from_alert(
            "cost_warning",
            "Budget 80%",
            {"cluster": "prod"},
        )
        assert event is None

    def test_uses_node_for_dedup(self, pd_client):
        pd_client.trigger_from_alert("oom", "OOM on node-01", {"cluster": "prod", "node": "node-01"})
        pd_client.trigger_from_alert("oom", "OOM on node-02", {"cluster": "prod", "node": "node-02"})
        assert len(pd_client.incidents) == 2


class TestFormatIncidentBlocks:
    def test_triggered_incident(self, pd_client):
        pd_client.trigger("oom", "OOM kill", cluster="prod", dedup_extra="n1")
        dedup_key = list(pd_client.incidents.keys())[0]
        blocks = pd_client.format_incident_blocks(dedup_key)
        assert len(blocks) == 2
        assert "OOM kill" in blocks[0]["text"]["text"]

    def test_missing_incident(self, pd_client):
        blocks = pd_client.format_incident_blocks("nonexistent")
        assert ":x:" in blocks[0]["text"]["text"]

    def test_includes_severity(self, pd_client):
        pd_client.trigger("thermal_throttle", "Hot GPU", cluster="prod", dedup_extra="n2")
        dedup_key = list(pd_client.incidents.keys())[0]
        blocks = pd_client.format_incident_blocks(dedup_key)
        fields = blocks[1]["fields"]
        sev_text = fields[0]["text"]
        assert "error" in sev_text


# --- Full Lifecycle ---


class TestFullLifecycle:
    def test_trigger_ack_resolve(self, pd_client):
        event = pd_client.trigger("nvlink_error", "NVLink errors on node-12", cluster="train", dedup_extra="node-12")
        assert event is not None

        dedup_key = event.dedup_key
        assert pd_client.incidents[dedup_key].status == "triggered"

        pd_client.acknowledge(dedup_key)
        assert pd_client.incidents[dedup_key].status == "acknowledged"

        pd_client.resolve(dedup_key)
        assert pd_client.incidents[dedup_key].status == "resolved"

        assert len(pd_client.get_open_incidents()) == 0
        assert len(pd_client.event_log) == 3  # trigger + ack + resolve

    def test_can_retrigger_after_resolve(self, pd_client):
        pd_client.trigger("oom", "OOM", cluster="prod", dedup_extra="node-01")
        dedup_key = list(pd_client.incidents.keys())[0]
        pd_client.resolve(dedup_key)

        event2 = pd_client.trigger("oom", "OOM again", cluster="prod", dedup_extra="node-01")
        assert event2 is not None
        assert pd_client.incidents[dedup_key].status == "triggered"
