"""Interactive Slack modals for Chamber bot.

Provides modal-based workflows:
  - GPU selection dropdown
  - Job template picker
  - Budget threshold setter
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# --- GPU Types & Templates ---

GPU_OPTIONS: List[Dict[str, str]] = [
    {"text": "H100 80GB", "value": "h100_80gb"},
    {"text": "A100 80GB", "value": "a100_80gb"},
    {"text": "A100 40GB", "value": "a100_40gb"},
    {"text": "L40S 48GB", "value": "l40s_48gb"},
    {"text": "A10G 24GB", "value": "a10g_24gb"},
]

JOB_TEMPLATES: List[Dict[str, Any]] = [
    {
        "name": "LLM Fine-tune",
        "value": "llm_finetune",
        "gpu_type": "h100_80gb",
        "gpu_count": 8,
        "description": "Fine-tune large language models with LoRA/QLoRA",
    },
    {
        "name": "Distributed Training",
        "value": "distributed_training",
        "gpu_type": "a100_80gb",
        "gpu_count": 16,
        "description": "Multi-node distributed training with DeepSpeed/FSDP",
    },
    {
        "name": "Image Generation",
        "value": "image_gen",
        "gpu_type": "a100_40gb",
        "gpu_count": 4,
        "description": "Stable Diffusion / SDXL fine-tuning",
    },
    {
        "name": "RL Training",
        "value": "rl_training",
        "gpu_type": "a100_40gb",
        "gpu_count": 2,
        "description": "Reinforcement learning policy training",
    },
    {
        "name": "Evaluation / Inference",
        "value": "eval_inference",
        "gpu_type": "a10g_24gb",
        "gpu_count": 1,
        "description": "Model evaluation or batch inference",
    },
]

BUDGET_PRESETS: List[Dict[str, Any]] = [
    {"label": "$10,000", "value": 10_000},
    {"label": "$25,000", "value": 25_000},
    {"label": "$50,000", "value": 50_000},
    {"label": "$100,000", "value": 100_000},
]

CLUSTER_OPTIONS: List[Dict[str, str]] = [
    {"text": "prod-us-west-2", "value": "prod-us-west-2"},
    {"text": "train-us-east-1", "value": "train-us-east-1"},
    {"text": "dev-eu-west-1", "value": "dev-eu-west-1"},
]


# --- Modal Builders ---


def build_gpu_select_modal(trigger_id: str) -> Dict[str, Any]:
    """Build a Slack modal for GPU selection."""
    return {
        "type": "modal",
        "callback_id": "gpu_select_modal",
        "title": {"type": "plain_text", "text": "Select GPUs"},
        "submit": {"type": "plain_text", "text": "Request GPUs"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": [
            {
                "type": "input",
                "block_id": "gpu_type_block",
                "label": {"type": "plain_text", "text": "GPU Type"},
                "element": {
                    "type": "static_select",
                    "action_id": "gpu_type_select",
                    "placeholder": {"type": "plain_text", "text": "Choose GPU type"},
                    "options": [
                        {
                            "text": {"type": "plain_text", "text": opt["text"]},
                            "value": opt["value"],
                        }
                        for opt in GPU_OPTIONS
                    ],
                },
            },
            {
                "type": "input",
                "block_id": "gpu_count_block",
                "label": {"type": "plain_text", "text": "Number of GPUs"},
                "element": {
                    "type": "static_select",
                    "action_id": "gpu_count_select",
                    "placeholder": {"type": "plain_text", "text": "How many?"},
                    "options": [
                        {
                            "text": {"type": "plain_text", "text": str(n)},
                            "value": str(n),
                        }
                        for n in [1, 2, 4, 8, 16, 32, 64]
                    ],
                },
            },
            {
                "type": "input",
                "block_id": "cluster_block",
                "label": {"type": "plain_text", "text": "Cluster"},
                "element": {
                    "type": "static_select",
                    "action_id": "cluster_select",
                    "placeholder": {"type": "plain_text", "text": "Target cluster"},
                    "options": [
                        {
                            "text": {"type": "plain_text", "text": opt["text"]},
                            "value": opt["value"],
                        }
                        for opt in CLUSTER_OPTIONS
                    ],
                },
            },
            {
                "type": "input",
                "block_id": "job_name_block",
                "label": {"type": "plain_text", "text": "Job Name"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "job_name_input",
                    "placeholder": {"type": "plain_text", "text": "my-training-job"},
                },
            },
        ],
    }


def build_job_template_modal(trigger_id: str) -> Dict[str, Any]:
    """Build a Slack modal for job template selection."""
    template_options = [
        {
            "text": {"type": "plain_text", "text": t["name"]},
            "value": t["value"],
            "description": {"type": "plain_text", "text": t["description"][:75]},
        }
        for t in JOB_TEMPLATES
    ]

    return {
        "type": "modal",
        "callback_id": "job_template_modal",
        "title": {"type": "plain_text", "text": "Job Templates"},
        "submit": {"type": "plain_text", "text": "Launch Job"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "Select a pre-configured job template to launch on your cluster.",
                },
            },
            {
                "type": "input",
                "block_id": "template_block",
                "label": {"type": "plain_text", "text": "Template"},
                "element": {
                    "type": "static_select",
                    "action_id": "template_select",
                    "placeholder": {"type": "plain_text", "text": "Choose a template"},
                    "options": template_options,
                },
            },
            {
                "type": "input",
                "block_id": "template_cluster_block",
                "label": {"type": "plain_text", "text": "Target Cluster"},
                "element": {
                    "type": "static_select",
                    "action_id": "template_cluster_select",
                    "placeholder": {"type": "plain_text", "text": "Where to run"},
                    "options": [
                        {
                            "text": {"type": "plain_text", "text": opt["text"]},
                            "value": opt["value"],
                        }
                        for opt in CLUSTER_OPTIONS
                    ],
                },
            },
            {
                "type": "input",
                "block_id": "template_name_block",
                "label": {"type": "plain_text", "text": "Job Name (optional)"},
                "optional": True,
                "element": {
                    "type": "plain_text_input",
                    "action_id": "template_name_input",
                    "placeholder": {"type": "plain_text", "text": "Override default name"},
                },
            },
        ],
    }


def build_budget_threshold_modal(
    trigger_id: str, current_budget: Optional[float] = None
) -> Dict[str, Any]:
    """Build a Slack modal for budget threshold configuration."""
    preset_options = [
        {
            "text": {"type": "plain_text", "text": p["label"]},
            "value": str(p["value"]),
        }
        for p in BUDGET_PRESETS
    ]

    blocks: List[Dict[str, Any]] = []

    if current_budget is not None:
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"Current monthly budget: *${current_budget:,.2f}*",
                },
            }
        )
        blocks.append({"type": "divider"})

    blocks.extend(
        [
            {
                "type": "input",
                "block_id": "budget_amount_block",
                "label": {"type": "plain_text", "text": "Monthly Budget"},
                "element": {
                    "type": "static_select",
                    "action_id": "budget_amount_select",
                    "placeholder": {"type": "plain_text", "text": "Select budget"},
                    "options": preset_options,
                },
            },
            {
                "type": "input",
                "block_id": "alert_thresholds_block",
                "label": {"type": "plain_text", "text": "Alert Thresholds (%)"},
                "element": {
                    "type": "multi_static_select",
                    "action_id": "alert_thresholds_select",
                    "placeholder": {"type": "plain_text", "text": "When to alert"},
                    "options": [
                        {"text": {"type": "plain_text", "text": f"{pct}%"}, "value": str(pct)}
                        for pct in [50, 70, 80, 90, 95, 100]
                    ],
                },
            },
            {
                "type": "input",
                "block_id": "notify_channel_block",
                "label": {"type": "plain_text", "text": "Notification Channel"},
                "element": {
                    "type": "channels_select",
                    "action_id": "notify_channel_select",
                    "placeholder": {"type": "plain_text", "text": "Select a channel"},
                },
            },
        ]
    )

    return {
        "type": "modal",
        "callback_id": "budget_threshold_modal",
        "title": {"type": "plain_text", "text": "Budget Settings"},
        "submit": {"type": "plain_text", "text": "Save"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": blocks,
    }


# --- Submission Parsers ---


def parse_gpu_select_submission(view: Dict[str, Any]) -> Dict[str, Any]:
    """Extract values from a GPU select modal submission."""
    values = view.get("state", {}).get("values", {})
    return {
        "gpu_type": values.get("gpu_type_block", {})
        .get("gpu_type_select", {})
        .get("selected_option", {})
        .get("value"),
        "gpu_count": int(
            values.get("gpu_count_block", {})
            .get("gpu_count_select", {})
            .get("selected_option", {})
            .get("value", "1")
        ),
        "cluster": values.get("cluster_block", {})
        .get("cluster_select", {})
        .get("selected_option", {})
        .get("value"),
        "job_name": values.get("job_name_block", {})
        .get("job_name_input", {})
        .get("value"),
    }


def parse_job_template_submission(view: Dict[str, Any]) -> Dict[str, Any]:
    """Extract values from a job template modal submission."""
    values = view.get("state", {}).get("values", {})
    template_value = (
        values.get("template_block", {})
        .get("template_select", {})
        .get("selected_option", {})
        .get("value")
    )

    # Look up full template details
    template = next((t for t in JOB_TEMPLATES if t["value"] == template_value), None)

    custom_name = (
        values.get("template_name_block", {})
        .get("template_name_input", {})
        .get("value")
    )

    return {
        "template": template_value,
        "template_details": template,
        "cluster": values.get("template_cluster_block", {})
        .get("template_cluster_select", {})
        .get("selected_option", {})
        .get("value"),
        "job_name": custom_name or (template["name"].lower().replace(" ", "-") if template else "job"),
    }


def parse_budget_threshold_submission(view: Dict[str, Any]) -> Dict[str, Any]:
    """Extract values from a budget threshold modal submission."""
    values = view.get("state", {}).get("values", {})

    selected_thresholds = (
        values.get("alert_thresholds_block", {})
        .get("alert_thresholds_select", {})
        .get("selected_options", [])
    )

    return {
        "budget": float(
            values.get("budget_amount_block", {})
            .get("budget_amount_select", {})
            .get("selected_option", {})
            .get("value", "0")
        ),
        "thresholds": sorted(int(opt.get("value", "0")) for opt in selected_thresholds),
        "notify_channel": values.get("notify_channel_block", {})
        .get("notify_channel_select", {})
        .get("selected_conversation"),
    }


# --- Slack Handlers ---


async def handle_gpu_select(ack, body, client):
    """Handle /chamber-gpu command — open GPU selection modal."""
    await ack()
    trigger_id = body.get("trigger_id")
    if not trigger_id:
        logger.error("No trigger_id in body")
        return
    modal = build_gpu_select_modal(trigger_id)
    await client.views_open(trigger_id=trigger_id, view=modal)
    logger.info("Opened GPU select modal for user %s", body.get("user_id"))


async def handle_job_template(ack, body, client):
    """Handle /chamber-template command — open job template modal."""
    await ack()
    trigger_id = body.get("trigger_id")
    if not trigger_id:
        logger.error("No trigger_id in body")
        return
    modal = build_job_template_modal(trigger_id)
    await client.views_open(trigger_id=trigger_id, view=modal)
    logger.info("Opened job template modal for user %s", body.get("user_id"))


async def handle_budget_settings(ack, body, client):
    """Handle /chamber-budget command — open budget threshold modal."""
    await ack()
    trigger_id = body.get("trigger_id")
    if not trigger_id:
        logger.error("No trigger_id in body")
        return
    modal = build_budget_threshold_modal(trigger_id, current_budget=60_000.0)
    await client.views_open(trigger_id=trigger_id, view=modal)
    logger.info("Opened budget settings modal for user %s", body.get("user_id"))


async def handle_gpu_select_submission(ack, view, client, body):
    """Handle GPU select modal submission."""
    parsed = parse_gpu_select_submission(view)
    errors = {}

    if not parsed["gpu_type"]:
        errors["gpu_type_block"] = "Please select a GPU type"
    if not parsed["cluster"]:
        errors["cluster_block"] = "Please select a cluster"
    if not parsed["job_name"]:
        errors["job_name_block"] = "Please enter a job name"

    if errors:
        await ack(response_action="errors", errors=errors)
        return

    await ack()
    user_id = body.get("user", {}).get("id", "unknown")
    logger.info(
        "GPU request from %s: %dx %s on %s (job=%s)",
        user_id,
        parsed["gpu_count"],
        parsed["gpu_type"],
        parsed["cluster"],
        parsed["job_name"],
    )

    await client.chat_postMessage(
        channel=user_id,
        text=(
            f"GPU request submitted: {parsed['gpu_count']}x {parsed['gpu_type']} "
            f"on {parsed['cluster']} for job `{parsed['job_name']}`"
        ),
    )


async def handle_job_template_submission(ack, view, client, body):
    """Handle job template modal submission."""
    parsed = parse_job_template_submission(view)
    errors = {}

    if not parsed["template"]:
        errors["template_block"] = "Please select a template"
    if not parsed["cluster"]:
        errors["template_cluster_block"] = "Please select a cluster"

    if errors:
        await ack(response_action="errors", errors=errors)
        return

    await ack()
    user_id = body.get("user", {}).get("id", "unknown")
    details = parsed["template_details"]
    gpu_info = f"{details['gpu_count']}x {details['gpu_type']}" if details else "N/A"
    logger.info(
        "Template job from %s: %s on %s (%s)",
        user_id,
        parsed["template"],
        parsed["cluster"],
        gpu_info,
    )

    await client.chat_postMessage(
        channel=user_id,
        text=(
            f"Job launched from template *{details['name'] if details else parsed['template']}*\n"
            f"Cluster: {parsed['cluster']} | GPUs: {gpu_info} | Name: `{parsed['job_name']}`"
        ),
    )


async def handle_budget_threshold_submission(ack, view, client, body):
    """Handle budget threshold modal submission."""
    parsed = parse_budget_threshold_submission(view)
    errors = {}

    if parsed["budget"] <= 0:
        errors["budget_amount_block"] = "Please select a budget amount"
    if not parsed["thresholds"]:
        errors["alert_thresholds_block"] = "Please select at least one threshold"

    if errors:
        await ack(response_action="errors", errors=errors)
        return

    await ack()
    user_id = body.get("user", {}).get("id", "unknown")
    logger.info(
        "Budget settings from %s: $%s, thresholds=%s, channel=%s",
        user_id,
        parsed["budget"],
        parsed["thresholds"],
        parsed["notify_channel"],
    )

    thresholds_str = ", ".join(f"{t}%" for t in parsed["thresholds"])
    await client.chat_postMessage(
        channel=user_id,
        text=(
            f"Budget settings saved:\n"
            f"Monthly budget: ${parsed['budget']:,.0f}\n"
            f"Alert thresholds: {thresholds_str}\n"
            f"Notification channel: <#{parsed['notify_channel']}>"
        ),
    )
