# Chamber Slack Bot

Slack bot for [Chamber](https://usechamber.io) GPU infrastructure alerts and management. Monitor GPU clusters, track training jobs, manage costs, and receive real-time alerts — all from Slack.

## Features

### Slash Commands

| Command | Description |
|---------|------------|
| `/chamber-status` | Cluster GPU utilization overview |
| `/chamber-status detail` | Detailed view with cluster health |
| `/chamber-status <cluster>` | Filter to a specific cluster |
| `/chamber-jobs` | Active training jobs |
| `/chamber-jobs all` | All recent jobs (incl. completed/failed) |
| `/chamber-jobs <job_id>` | Detailed view of a single job |
| `/chamber-jobs user <team>` | Filter jobs by user/team |
| `/chamber-jobs cluster <name>` | Filter jobs by cluster |
| `/chamber-cost` | Current spend and budget forecast |
| `/chamber-cost breakdown` | Cost breakdown by cluster and team |
| `/chamber-alert` | View alert configuration |
| `/chamber-alert enable/disable <type>` | Toggle alert types |
| `/chamber-alert set <key> <value>` | Configure thresholds |
| `/chamber-alert history [type]` | View recent alert history |
| `/chamber-alert channel add/remove <#channel>` | Manage notification channels |

### Alert Types

- **GPU Idle** — Detects allocated but underutilized GPUs beyond configurable thresholds
- **OOM (Out of Memory)** — Fires on GPU memory kill events
- **Job Completion** — Notifies on job success, failure, or OOM kill
- **Cost Warnings** — Budget threshold alerts (80%, 90%, 100%)
- **Daily Digest** — Scheduled infrastructure summary with utilization, jobs, costs, and OOM events

### App Home Tab

Rich home tab showing available commands and active alert types.

## Setup

### Prerequisites

- Python 3.11+
- A Slack workspace with a configured Slack app (Bot Token, Signing Secret, App Token for Socket Mode)

### Install

```bash
pip install -r requirements.txt
```

### Configure

```bash
cp .env.example .env
# Edit .env with your Slack tokens and Chamber API key
```

### Run

```bash
PYTHONPATH=src python -m chamber_slack.bot
```

### Docker

```bash
docker build -t chamber-slack-bot .
docker run --env-file .env chamber-slack-bot
```

## Development

### Run Tests

```bash
PYTHONPATH=src pytest
```

### Project Structure

```
src/chamber_slack/
  bot.py                    # Main Slack Bolt application
  chamber_client.py         # Chamber API wrapper (mock data)
  config.py                 # Pydantic settings
  formatters.py             # Slack Block Kit message builders
  commands/
    status.py               # /chamber-status handler
    jobs.py                 # /chamber-jobs handler
    cost.py                 # /chamber-cost handler
    alerts.py               # /chamber-alert handler
  alerts/
    config.py               # SQLite-backed alert config
    engine.py               # Alert orchestrator
    gpu_idle.py             # GPU idle checker
    oom.py                  # OOM checker
    job_completion.py       # Job status transition checker
    cost_warning.py         # Budget threshold checker
    daily_digest.py         # Daily summary generator
tests/
  conftest.py               # Shared fixtures
  test_chamber_client.py    # API client tests
  test_formatters.py        # Block Kit formatter tests
  test_alert_config.py      # Alert config/DB tests
  test_alert_engine.py      # Engine orchestration tests
  test_alert_gpu_idle.py    # GPU idle checker tests
  test_alert_oom.py         # OOM checker tests
  test_alert_job_completion.py  # Job completion tests
  test_alert_cost_warning.py    # Cost warning tests
  test_alert_daily_digest.py    # Daily digest tests
  test_command_status.py    # /chamber-status tests
  test_command_jobs.py      # /chamber-jobs tests
  test_command_cost.py      # /chamber-cost tests
  test_command_alerts.py    # /chamber-alert tests
```

## Chamber

[Chamber](https://usechamber.io) is autopilot for AI infrastructure. We help enterprises maximize GPU utilization and run ~50% more workloads on the same hardware. YC W26.
