# Chamber Slack Bot - Architecture

## System Overview

```
┌─────────────────┐
│  Slack Users    │
└────────┬────────┘
         │ Slash Commands
         │ (/chamber-status, /chamber-jobs, etc.)
         ▼
┌─────────────────────────────────────────┐
│         Slack API (Socket Mode)         │
└────────────────┬────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────┐
│         Chamber Slack Bot                │
│   ┌─────────────────────────────────┐   │
│   │  Slack Bolt App (bot.py)        │   │
│   │  - Event handlers               │   │
│   │  - Command routing              │   │
│   │  - Home tab                     │   │
│   └──────────┬──────────────────────┘   │
│              │                           │
│   ┏━━━━━━━━━━┻━━━━━━━━━━━┓              │
│   ▼                       ▼              │
│ ┌──────────────┐  ┌────────────────┐    │
│ │  Commands    │  │  Alert Engine  │    │
│ │              │  │                │    │
│ │ • status.py  │  │ • engine.py    │    │
│ │ • jobs.py    │  │ • config.py    │    │
│ │ • cost.py    │  │                │    │
│ │ • alerts.py  │  │ Monitors:      │    │
│ └──────┬───────┘  │ - Idle GPUs    │    │
│        │          │ - Cost limits  │    │
│        │          │ - Job status   │    │
│        │          │ - Failures     │    │
│        │          └────────┬───────┘    │
│        │                   │            │
│        └─────┬─────────────┘            │
│              │                           │
│   ┌──────────▼──────────────────────┐   │
│   │  Chamber API Client             │   │
│   │  (chamber_client.py)            │   │
│   │                                 │   │
│   │  • get_cluster_status()         │   │
│   │  • get_active_jobs()            │   │
│   │  • get_cost_metrics()           │   │
│   │  • check_alerts()               │   │
│   └──────────┬──────────────────────┘   │
│              │                           │
│   ┌──────────▼──────────────────────┐   │
│   │  Block Kit Formatters           │   │
│   │  (formatters.py)                │   │
│   │                                 │   │
│   │  • format_status_message()      │   │
│   │  • format_jobs_message()        │   │
│   │  • format_cost_message()        │   │
│   │  • format_alert_notification()  │   │
│   └─────────────────────────────────┘   │
│                                          │
│   ┌─────────────────────────────────┐   │
│   │  SQLite Database                │   │
│   │  (chamber_bot.db)               │   │
│   │                                 │   │
│   │  • alert_config                 │   │
│   │  • alert_history                │   │
│   │  • notification_channels        │   │
│   └─────────────────────────────────┘   │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│     Chamber Platform API                 │
│     (https://api.usechamber.io)          │
│                                          │
│  • Kubernetes cluster metrics            │
│  • GPU utilization data                  │
│  • Training job status                   │
│  • Cost and billing data                 │
└──────────────────────────────────────────┘
```

## Component Responsibilities

### 1. **bot.py** - Main Application
- Initializes Slack Bolt app
- Registers slash command handlers
- Manages alert engine lifecycle
- Sends alert notifications to configured Slack channels
- Handles Socket Mode connection

### 2. **Commands** (`commands/`)
Each command handler follows a simple pattern:
```python
async def handle_<command>(ack, respond, chamber_client):
    await ack()  # Acknowledge the command immediately
    data = await chamber_client.get_<data>()  # Fetch from Chamber API
    blocks = format_<type>_message(data)  # Format as Slack blocks
    await respond(blocks=blocks)  # Send to user
```

- **status.py**: GPU cluster utilization summary
- **jobs.py**: Active training jobs with progress
- **cost.py**: Spend tracking and forecasts
- **alerts.py**: Alert configuration management

### 3. **Chamber API Client** (`chamber_client.py`)
Clean interface to Chamber's backend:
- Abstracts API calls
- Pydantic models for type safety
- Currently mocked for development
- Easy to swap with real HTTP client

### 4. **Alert Engine** (`alerts/`)

**engine.py**:
- Background loop checking conditions every N seconds
- Stateful tracking (idle GPU duration, cost thresholds crossed)
- Generates `Alert` objects when thresholds exceeded
- Prevents duplicate alerts

**config.py**:
- SQLite-based configuration storage
- Alert history logging
- Notification channel management
- Get/set configuration values

### 5. **Formatters** (`formatters.py`)
Converts data models to Slack Block Kit JSON:
- Rich cards with sections, fields, dividers
- Progress bars for job completion
- Color-coded status indicators
- Context timestamps

## Data Flow

### Command Flow
```
User types /chamber-status
    ↓
Slack sends command event to bot
    ↓
bot.py routes to handle_status()
    ↓
handle_status() calls chamber_client.get_cluster_status()
    ↓
Chamber API returns GPUUtilization objects
    ↓
format_status_message() converts to Block Kit blocks
    ↓
respond(blocks=blocks) sends message to user
    ↓
User sees rich formatted status card
```

### Alert Flow
```
Alert engine loop runs every 5 minutes
    ↓
engine.py checks conditions:
  - Idle GPUs?
  - Cost over threshold?
  - Jobs completed/failed?
    ↓
Conditions met → Create Alert object
    ↓
Log alert to alert_history table
    ↓
Get notification channels from config
    ↓
For each matching channel:
  - Format alert as Block Kit
  - Post message to Slack channel
    ↓
Users in channel receive notification
```

## Database Schema

### `alert_config`
```sql
CREATE TABLE alert_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Stores key-value configuration:
- `idle_gpu_threshold_minutes`: 30
- `cost_thresholds`: "[80, 90, 100]"
- `digest_schedule`: "daily"

### `alert_history`
```sql
CREATE TABLE alert_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    details TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    acknowledged BOOLEAN DEFAULT 0
);
```

Audit log of all alerts triggered.

### `notification_channels`
```sql
CREATE TABLE notification_channels (
    channel_id TEXT PRIMARY KEY,
    channel_name TEXT NOT NULL,
    alert_types TEXT NOT NULL,  -- JSON array
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Maps Slack channels to alert types they should receive.

## Alert Types

| Type | Severity | Trigger Condition |
|------|----------|------------------|
| `idle_gpu` | warning | GPU allocated but <20% utilized for >30min |
| `job_complete` | info | Training job finishes successfully |
| `failure` | critical | Job fails or OOM error |
| `cost_warning` | warning/critical | Budget reaches 80%, 90%, or 100% |

## Extension Points

### Adding a New Command

1. Create handler in `commands/new_command.py`
2. Implement data fetching from Chamber client
3. Create formatter in `formatters.py`
4. Register in `bot.py`:
   ```python
   @app.command("/chamber-new")
   async def new_command(ack, respond, command):
       await handle_new(ack, respond, chamber_client)
   ```
5. Add to Slack app configuration

### Adding a New Alert Type

1. Add check method to `alerts/engine.py`:
   ```python
   async def _check_new_condition(self, config):
       # Check condition
       # Return list of Alert objects
       return alerts
   ```
2. Call from `_check_all_conditions()`
3. Add configuration keys to default config
4. Update formatters if needed

### Integrating Real Chamber API

Replace mock implementations in `chamber_client.py`:
```python
async def get_cluster_status(self) -> List[GPUUtilization]:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{self.api_url}/clusters/status",
            headers={"Authorization": f"Bearer {self.api_key}"}
        )
        data = response.json()
        return [GPUUtilization(**cluster) for cluster in data["clusters"]]
```

## Deployment Considerations

### Scaling
- **Single instance recommended**: Alert engine should run once to avoid duplicate notifications
- If scaling needed: Move alert engine to separate service with leader election

### Persistence
- SQLite sufficient for single instance
- For HA: Migrate to PostgreSQL/MySQL

### Monitoring
- Add logging to external service (e.g., Datadog, Sentry)
- Track command latency
- Monitor alert trigger frequency

### Security
- Rotate Slack tokens regularly
- Store secrets in environment variables or secret manager
- Use HTTPS for all API calls
- Validate webhook signatures if using Events API

## Testing Strategy

### Unit Tests
- Mock Chamber API responses
- Test formatters with sample data
- Verify alert logic with controlled inputs

### Integration Tests
- Use test Slack workspace
- Verify commands end-to-end
- Test alert notifications

### Load Tests
- Simulate high command volume
- Test alert engine with many conditions

---

Built with modularity and extensibility in mind. Each component has a single responsibility and clean interfaces.
