# Chamber Slack Bot

GPU infrastructure alerts and management for [Chamber](https://usechamber.io) - the autopilot for AI infrastructure helping enterprises maximize GPU utilization across Kubernetes clusters.

## Features

### 📊 Slash Commands

- **`/chamber-status`** - Show cluster GPU utilization summary
- **`/chamber-jobs`** - List active training jobs with progress
- **`/chamber-cost`** - Show current spend and forecast
- **`/chamber-alert`** - Configure alert thresholds

### 🔔 Automatic Alerts

The bot proactively monitors your infrastructure and sends alerts for:

- **GPU Idle Alerts** - When GPUs are allocated but <20% utilized for >30 minutes
- **Job Completion Notifications** - When training jobs complete or fail
- **Cost Budget Warnings** - At 80%, 90%, and 100% of monthly budget
- **OOM/Failure Alerts** - Out-of-memory errors and infrastructure failures with diagnostics
- **Daily/Weekly Utilization Digest** - Scheduled summaries of GPU usage

### 🏗️ Architecture

```
chamber-slack-bot/
├── src/chamber_slack/
│   ├── bot.py                  # Main Slack Bolt application
│   ├── chamber_client.py       # Chamber API wrapper
│   ├── formatters.py           # Slack Block Kit message builders
│   ├── commands/               # Slash command handlers
│   │   ├── status.py
│   │   ├── jobs.py
│   │   ├── cost.py
│   │   └── alerts.py
│   └── alerts/                 # Alert engine
│       ├── config.py           # SQLite configuration storage
│       └── engine.py           # Alert monitoring logic
├── tests/                      # Unit tests
├── Dockerfile                  # Container deployment
└── requirements.txt            # Python dependencies
```

**Stack:**
- Python 3.11+
- Slack Bolt SDK (async)
- FastAPI (for webhook endpoints if needed)
- SQLite (alert config and history)
- Matplotlib (for utilization charts)

## Setup

### Prerequisites

1. **Slack App Setup**
   - Create a new Slack app at [api.slack.com/apps](https://api.slack.com/apps)
   - Enable Socket Mode
   - Add the following **Bot Token Scopes**:
     - `chat:write`
     - `commands`
     - `channels:read`
     - `groups:read`
   - Install the app to your workspace
   - Copy the **Bot User OAuth Token** and **App-Level Token**

2. **Slack Slash Commands**
   
   Create the following slash commands in your Slack app:
   - `/chamber-status`
   - `/chamber-jobs`
   - `/chamber-cost`
   - `/chamber-alert`

3. **Chamber API Credentials**
   - Get your Chamber API key from the Chamber dashboard
   - API URL: `https://api.usechamber.io`

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd chamber-slack-bot
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```

   Edit `.env` and set:
   ```bash
   SLACK_BOT_TOKEN=xoxb-your-bot-token
   SLACK_SIGNING_SECRET=your-signing-secret
   SLACK_APP_TOKEN=xapp-your-app-token
   
   CHAMBER_API_URL=https://api.usechamber.io
   CHAMBER_API_KEY=your-chamber-api-key
   
   DATABASE_PATH=./chamber_bot.db
   ALERT_CHECK_INTERVAL_SECONDS=300
   ```

4. **Run the bot:**
   ```bash
   python -m src.chamber_slack.bot
   ```

   Or using Docker:
   ```bash
   docker build -t chamber-slack-bot .
   docker run --env-file .env chamber-slack-bot
   ```

## Usage

### Commands

**Check GPU status:**
```
/chamber-status
```

**View active jobs:**
```
/chamber-jobs
```

**Check costs:**
```
/chamber-cost
```

**Configure alerts:**
```
/chamber-alert                              # Show current config
/chamber-alert set idle_threshold 45        # Set idle GPU threshold to 45 min
/chamber-alert enable cost_alerts           # Enable cost alerts
/chamber-alert disable job_complete         # Disable job completion alerts
```

### Alert Configuration

Alert thresholds can be customized via `/chamber-alert`:

| Setting | Default | Description |
|---------|---------|-------------|
| `idle_gpu_threshold_minutes` | 30 | Minutes before idle GPU alert |
| `idle_gpu_utilization_threshold` | 20 | Utilization % below which GPU is "idle" |
| `cost_thresholds` | [80, 90, 100] | Budget % thresholds for alerts |
| `digest_schedule` | daily | Digest frequency (daily/weekly) |
| `digest_time` | 09:00 | Time to send digest (24h format) |

### Setting Up Alert Channels

To receive alerts in a specific channel, use the Chamber API or database:

```python
from chamber_slack.alerts import AlertConfig

config = AlertConfig("./chamber_bot.db")
await config.add_notification_channel(
    channel_id="C12345ABCD",
    channel_name="gpu-alerts",
    alert_types=["idle_gpu", "cost_warning", "job_complete", "failure", "all"]
)
```

## Development

### Running Tests

```bash
pytest tests/
```

With coverage:
```bash
pytest --cov=chamber_slack tests/
```

### Code Quality

Format code:
```bash
black src/ tests/
```

Lint:
```bash
ruff check src/ tests/
```

### Project Structure

- **`src/chamber_slack/bot.py`** - Main bot application, registers command handlers
- **`src/chamber_slack/chamber_client.py`** - Chamber API client (currently mocked)
- **`src/chamber_slack/formatters.py`** - Slack Block Kit message builders
- **`src/chamber_slack/commands/`** - Individual command handlers
- **`src/chamber_slack/alerts/`** - Alert engine and configuration
- **`tests/`** - Unit tests

## Chamber API Integration

Currently, the bot uses **mocked data** for development. To integrate with the real Chamber API:

1. Replace mock implementations in `chamber_client.py` with actual HTTP calls:
   ```python
   async def get_cluster_status(self) -> List[GPUUtilization]:
       async with httpx.AsyncClient() as client:
           response = await client.get(
               f"{self.api_url}/clusters/status",
               headers={"Authorization": f"Bearer {self.api_key}"}
           )
           response.raise_for_status()
           data = response.json()
           return [GPUUtilization(**cluster) for cluster in data["clusters"]]
   ```

2. Update the data models in `chamber_client.py` to match Chamber's API schema

3. Handle authentication, rate limiting, and error cases

## Deployment

### Docker

Build and run:
```bash
docker build -t chamber-slack-bot .
docker run -d \
  --name chamber-bot \
  --env-file .env \
  --restart unless-stopped \
  chamber-slack-bot
```

### Kubernetes

Example deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: chamber-slack-bot
spec:
  replicas: 1
  selector:
    matchLabels:
      app: chamber-slack-bot
  template:
    metadata:
      labels:
        app: chamber-slack-bot
    spec:
      containers:
      - name: bot
        image: chamber-slack-bot:latest
        envFrom:
        - secretRef:
            name: chamber-slack-secrets
        volumeMounts:
        - name: data
          mountPath: /app/data
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: chamber-bot-data
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

For issues or questions:
- GitHub Issues: [repository-url]/issues
- Chamber Support: support@usechamber.io
- Slack: #chamber-support

---

Built with ❤️ for the Chamber community
