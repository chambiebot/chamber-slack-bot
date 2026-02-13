"""Tests for interactive Slack modals."""

import pytest
import pytest_asyncio

from chamber_slack.commands.interactive import (
    GPU_OPTIONS,
    JOB_TEMPLATES,
    BUDGET_PRESETS,
    CLUSTER_OPTIONS,
    build_gpu_select_modal,
    build_job_template_modal,
    build_budget_threshold_modal,
    parse_gpu_select_submission,
    parse_job_template_submission,
    parse_budget_threshold_submission,
    handle_gpu_select,
    handle_job_template,
    handle_budget_settings,
    handle_gpu_select_submission,
    handle_job_template_submission,
    handle_budget_threshold_submission,
)


# --- Constants ---


class TestConstants:
    def test_gpu_options_not_empty(self):
        assert len(GPU_OPTIONS) >= 3

    def test_gpu_options_have_text_and_value(self):
        for opt in GPU_OPTIONS:
            assert "text" in opt
            assert "value" in opt

    def test_job_templates_not_empty(self):
        assert len(JOB_TEMPLATES) >= 3

    def test_job_templates_have_required_fields(self):
        for t in JOB_TEMPLATES:
            assert "name" in t
            assert "value" in t
            assert "gpu_type" in t
            assert "gpu_count" in t
            assert "description" in t

    def test_budget_presets_ascending(self):
        values = [p["value"] for p in BUDGET_PRESETS]
        assert values == sorted(values)

    def test_cluster_options_have_text_and_value(self):
        for opt in CLUSTER_OPTIONS:
            assert "text" in opt
            assert "value" in opt


# --- Modal Builders ---


class TestBuildGPUSelectModal:
    def test_returns_modal_dict(self):
        modal = build_gpu_select_modal("trigger123")
        assert modal["type"] == "modal"
        assert modal["callback_id"] == "gpu_select_modal"

    def test_has_submit_and_close(self):
        modal = build_gpu_select_modal("trigger123")
        assert modal["submit"]["text"] == "Request GPUs"
        assert modal["close"]["text"] == "Cancel"

    def test_has_four_input_blocks(self):
        modal = build_gpu_select_modal("trigger123")
        input_blocks = [b for b in modal["blocks"] if b["type"] == "input"]
        assert len(input_blocks) == 4  # gpu_type, gpu_count, cluster, job_name

    def test_gpu_type_options_match(self):
        modal = build_gpu_select_modal("trigger123")
        gpu_block = next(b for b in modal["blocks"] if b.get("block_id") == "gpu_type_block")
        options = gpu_block["element"]["options"]
        assert len(options) == len(GPU_OPTIONS)

    def test_gpu_count_options(self):
        modal = build_gpu_select_modal("trigger123")
        count_block = next(b for b in modal["blocks"] if b.get("block_id") == "gpu_count_block")
        options = count_block["element"]["options"]
        values = [int(o["value"]) for o in options]
        assert 1 in values
        assert 64 in values


class TestBuildJobTemplateModal:
    def test_returns_modal_dict(self):
        modal = build_job_template_modal("trigger456")
        assert modal["type"] == "modal"
        assert modal["callback_id"] == "job_template_modal"

    def test_has_submit(self):
        modal = build_job_template_modal("trigger456")
        assert modal["submit"]["text"] == "Launch Job"

    def test_template_options_match(self):
        modal = build_job_template_modal("trigger456")
        template_block = next(b for b in modal["blocks"] if b.get("block_id") == "template_block")
        options = template_block["element"]["options"]
        assert len(options) == len(JOB_TEMPLATES)

    def test_optional_name_field(self):
        modal = build_job_template_modal("trigger456")
        name_block = next(b for b in modal["blocks"] if b.get("block_id") == "template_name_block")
        assert name_block.get("optional") is True


class TestBuildBudgetThresholdModal:
    def test_returns_modal_dict(self):
        modal = build_budget_threshold_modal("trigger789")
        assert modal["type"] == "modal"
        assert modal["callback_id"] == "budget_threshold_modal"

    def test_has_submit(self):
        modal = build_budget_threshold_modal("trigger789")
        assert modal["submit"]["text"] == "Save"

    def test_shows_current_budget_when_provided(self):
        modal = build_budget_threshold_modal("trigger789", current_budget=50_000.0)
        texts = [
            b.get("text", {}).get("text", "")
            for b in modal["blocks"]
            if b["type"] == "section"
        ]
        assert any("$50,000" in t for t in texts)

    def test_no_current_budget_section_when_none(self):
        modal = build_budget_threshold_modal("trigger789")
        section_texts = [
            b.get("text", {}).get("text", "")
            for b in modal["blocks"]
            if b["type"] == "section"
        ]
        assert not any("Current monthly budget" in t for t in section_texts)

    def test_multi_select_thresholds(self):
        modal = build_budget_threshold_modal("trigger789")
        threshold_block = next(
            b for b in modal["blocks"] if b.get("block_id") == "alert_thresholds_block"
        )
        assert threshold_block["element"]["type"] == "multi_static_select"


# --- Parsers ---


class TestParseGPUSelectSubmission:
    def test_parses_complete_submission(self):
        view = {
            "state": {
                "values": {
                    "gpu_type_block": {
                        "gpu_type_select": {
                            "selected_option": {"value": "h100_80gb"}
                        }
                    },
                    "gpu_count_block": {
                        "gpu_count_select": {
                            "selected_option": {"value": "8"}
                        }
                    },
                    "cluster_block": {
                        "cluster_select": {
                            "selected_option": {"value": "prod-us-west-2"}
                        }
                    },
                    "job_name_block": {
                        "job_name_input": {"value": "my-finetune"}
                    },
                }
            }
        }
        result = parse_gpu_select_submission(view)
        assert result["gpu_type"] == "h100_80gb"
        assert result["gpu_count"] == 8
        assert result["cluster"] == "prod-us-west-2"
        assert result["job_name"] == "my-finetune"

    def test_handles_empty_view(self):
        result = parse_gpu_select_submission({})
        assert result["gpu_type"] is None
        assert result["gpu_count"] == 1  # default
        assert result["cluster"] is None


class TestParseJobTemplateSubmission:
    def test_parses_with_template_match(self):
        view = {
            "state": {
                "values": {
                    "template_block": {
                        "template_select": {
                            "selected_option": {"value": "llm_finetune"}
                        }
                    },
                    "template_cluster_block": {
                        "template_cluster_select": {
                            "selected_option": {"value": "train-us-east-1"}
                        }
                    },
                    "template_name_block": {
                        "template_name_input": {"value": None}
                    },
                }
            }
        }
        result = parse_job_template_submission(view)
        assert result["template"] == "llm_finetune"
        assert result["template_details"] is not None
        assert result["template_details"]["name"] == "LLM Fine-tune"
        assert result["cluster"] == "train-us-east-1"
        # Default name from template
        assert result["job_name"] == "llm-fine-tune"

    def test_custom_name_overrides(self):
        view = {
            "state": {
                "values": {
                    "template_block": {
                        "template_select": {
                            "selected_option": {"value": "llm_finetune"}
                        }
                    },
                    "template_cluster_block": {
                        "template_cluster_select": {
                            "selected_option": {"value": "prod-us-west-2"}
                        }
                    },
                    "template_name_block": {
                        "template_name_input": {"value": "custom-job-name"}
                    },
                }
            }
        }
        result = parse_job_template_submission(view)
        assert result["job_name"] == "custom-job-name"


class TestParseBudgetThresholdSubmission:
    def test_parses_complete_submission(self):
        view = {
            "state": {
                "values": {
                    "budget_amount_block": {
                        "budget_amount_select": {
                            "selected_option": {"value": "50000"}
                        }
                    },
                    "alert_thresholds_block": {
                        "alert_thresholds_select": {
                            "selected_options": [
                                {"value": "80"},
                                {"value": "90"},
                                {"value": "100"},
                            ]
                        }
                    },
                    "notify_channel_block": {
                        "notify_channel_select": {
                            "selected_conversation": "C1234567"
                        }
                    },
                }
            }
        }
        result = parse_budget_threshold_submission(view)
        assert result["budget"] == 50_000.0
        assert result["thresholds"] == [80, 90, 100]
        assert result["notify_channel"] == "C1234567"

    def test_thresholds_sorted(self):
        view = {
            "state": {
                "values": {
                    "budget_amount_block": {
                        "budget_amount_select": {
                            "selected_option": {"value": "10000"}
                        }
                    },
                    "alert_thresholds_block": {
                        "alert_thresholds_select": {
                            "selected_options": [
                                {"value": "100"},
                                {"value": "50"},
                                {"value": "80"},
                            ]
                        }
                    },
                    "notify_channel_block": {
                        "notify_channel_select": {
                            "selected_conversation": "C999"
                        }
                    },
                }
            }
        }
        result = parse_budget_threshold_submission(view)
        assert result["thresholds"] == [50, 80, 100]


# --- Handlers ---


class MockSlackClient:
    def __init__(self):
        self.views_opened = []
        self.messages_sent = []

    async def views_open(self, trigger_id, view):
        self.views_opened.append({"trigger_id": trigger_id, "view": view})

    async def chat_postMessage(self, channel, text=None, blocks=None):
        self.messages_sent.append({"channel": channel, "text": text, "blocks": blocks})


@pytest.fixture
def mock_client():
    return MockSlackClient()


@pytest.fixture
def mock_ack():
    calls = []

    async def _ack(**kwargs):
        calls.append(kwargs)

    _ack.calls = calls
    return _ack


class TestHandleGPUSelect:
    @pytest.mark.asyncio
    async def test_opens_modal(self, mock_ack, mock_client):
        body = {"trigger_id": "T123", "user_id": "U001"}
        await handle_gpu_select(mock_ack, body, mock_client)
        assert len(mock_ack.calls) == 1
        assert len(mock_client.views_opened) == 1
        assert mock_client.views_opened[0]["trigger_id"] == "T123"

    @pytest.mark.asyncio
    async def test_no_trigger_id(self, mock_ack, mock_client):
        body = {"user_id": "U001"}
        await handle_gpu_select(mock_ack, body, mock_client)
        assert len(mock_ack.calls) == 1
        assert len(mock_client.views_opened) == 0


class TestHandleJobTemplate:
    @pytest.mark.asyncio
    async def test_opens_modal(self, mock_ack, mock_client):
        body = {"trigger_id": "T456", "user_id": "U002"}
        await handle_job_template(mock_ack, body, mock_client)
        assert len(mock_client.views_opened) == 1
        view = mock_client.views_opened[0]["view"]
        assert view["callback_id"] == "job_template_modal"


class TestHandleBudgetSettings:
    @pytest.mark.asyncio
    async def test_opens_modal(self, mock_ack, mock_client):
        body = {"trigger_id": "T789", "user_id": "U003"}
        await handle_budget_settings(mock_ack, body, mock_client)
        assert len(mock_client.views_opened) == 1
        view = mock_client.views_opened[0]["view"]
        assert view["callback_id"] == "budget_threshold_modal"


class TestHandleGPUSelectSubmission:
    @pytest.mark.asyncio
    async def test_valid_submission(self, mock_ack, mock_client):
        view = {
            "state": {
                "values": {
                    "gpu_type_block": {"gpu_type_select": {"selected_option": {"value": "h100_80gb"}}},
                    "gpu_count_block": {"gpu_count_select": {"selected_option": {"value": "4"}}},
                    "cluster_block": {"cluster_select": {"selected_option": {"value": "prod-us-west-2"}}},
                    "job_name_block": {"job_name_input": {"value": "test-job"}},
                }
            }
        }
        body = {"user": {"id": "U001"}}
        await handle_gpu_select_submission(mock_ack, view, mock_client, body)
        assert len(mock_ack.calls) == 1
        assert mock_ack.calls[0] == {}  # plain ack, no errors
        assert len(mock_client.messages_sent) == 1
        assert "4x h100_80gb" in mock_client.messages_sent[0]["text"]

    @pytest.mark.asyncio
    async def test_missing_fields_returns_errors(self, mock_ack, mock_client):
        view = {"state": {"values": {}}}
        body = {"user": {"id": "U001"}}
        await handle_gpu_select_submission(mock_ack, view, mock_client, body)
        assert len(mock_ack.calls) == 1
        assert mock_ack.calls[0].get("response_action") == "errors"
        assert len(mock_client.messages_sent) == 0


class TestHandleJobTemplateSubmission:
    @pytest.mark.asyncio
    async def test_valid_submission(self, mock_ack, mock_client):
        view = {
            "state": {
                "values": {
                    "template_block": {"template_select": {"selected_option": {"value": "llm_finetune"}}},
                    "template_cluster_block": {"template_cluster_select": {"selected_option": {"value": "prod-us-west-2"}}},
                    "template_name_block": {"template_name_input": {"value": "my-job"}},
                }
            }
        }
        body = {"user": {"id": "U001"}}
        await handle_job_template_submission(mock_ack, view, mock_client, body)
        assert mock_ack.calls[0] == {}
        assert "LLM Fine-tune" in mock_client.messages_sent[0]["text"]

    @pytest.mark.asyncio
    async def test_missing_template_returns_error(self, mock_ack, mock_client):
        view = {"state": {"values": {}}}
        body = {"user": {"id": "U001"}}
        await handle_job_template_submission(mock_ack, view, mock_client, body)
        assert mock_ack.calls[0].get("response_action") == "errors"


class TestHandleBudgetThresholdSubmission:
    @pytest.mark.asyncio
    async def test_valid_submission(self, mock_ack, mock_client):
        view = {
            "state": {
                "values": {
                    "budget_amount_block": {"budget_amount_select": {"selected_option": {"value": "25000"}}},
                    "alert_thresholds_block": {"alert_thresholds_select": {"selected_options": [{"value": "80"}, {"value": "90"}]}},
                    "notify_channel_block": {"notify_channel_select": {"selected_conversation": "C123"}},
                }
            }
        }
        body = {"user": {"id": "U001"}}
        await handle_budget_threshold_submission(mock_ack, view, mock_client, body)
        assert mock_ack.calls[0] == {}
        msg = mock_client.messages_sent[0]["text"]
        assert "$25,000" in msg
        assert "80%" in msg

    @pytest.mark.asyncio
    async def test_zero_budget_returns_error(self, mock_ack, mock_client):
        view = {
            "state": {
                "values": {
                    "budget_amount_block": {"budget_amount_select": {"selected_option": {"value": "0"}}},
                    "alert_thresholds_block": {"alert_thresholds_select": {"selected_options": []}},
                    "notify_channel_block": {"notify_channel_select": {"selected_conversation": "C123"}},
                }
            }
        }
        body = {"user": {"id": "U001"}}
        await handle_budget_threshold_submission(mock_ack, view, mock_client, body)
        assert mock_ack.calls[0].get("response_action") == "errors"
