# Chamber Slack Bot - Quick Start Guide

Get the Chamber Slack Bot running in 5 minutes!

## Prerequisites

- Python 3.11+
- Slack workspace admin access
- Chamber account (or use mock data for testing)

## 1. Create Slack App

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → **From scratch**

2. **Enable Socket Mode**
   - Settings → Socket Mode → Enable
   - Generate an App-Level Token with scope `connections:write`
   - Save the token (starts with `xapp-`)

3. **Add Bot Scopes**
   - OAuth & Permissions → Bot Token Scopes:
     - `chat:write`
     - `commands`
     - `channels:read`
     - `groups:read`

4. **Create Slash Commands**
   - Slash Commands → Create New Command (repeat for each):
     - `/chamber-status` - "Show GPU cluster status"
     - `/chamber-jobs` - "List active training jobs"
     - `/chamber-cost` - "Show cost and spend"
     - `/chamber-alert` - "Configure alert settings"
   - Request URL: `https://dummy.url` (Socket Mode doesn't use this)

5. **Install to Workspace**
   - Install App → Copy the **Bot User OAuth Token** (starts with `xoxb-`)

## 2. Configure Bot

```bash
# Clone or navigate to the project
cd chamber-slack-bot

# Copy environment template
cp .env.example .env

# Edit .env with your tokens
nano .env
```

Set these values in `.env`:
```bash
SLACK_BOT_TOKEN=xoxb-your-bot-token-here
SLACK_SIGNING_SECRET=your-signing-secret-here
SLACK_APP_TOKEN=xapp-your-app-token-here

# For testing with mock data, leave these as-is:
CHAMBER_API_URL=https://api.usechamber.io
CHAMBER_API_KEY=mock-key
```

## 3. Install Dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## 4. Run the Bot

```bash
python -m src.chamber_slack.bot
```

You should see:
```
INFO Chamber Slack Bot initialized
INFO Registered command handlers
INFO Alert monitoring started
INFO Starting bot in Socket Mode...
INFO ⚡️ Bolt app is running!
```

## 5. Test in Slack

Open Slack and try:

1. **`/chamber-status`** - See GPU utilization across clusters
2. **`/chamber-jobs`** - View active training jobs
3. **`/chamber-cost`** - Check current spend and forecast
4. **`/chamber-alert`** - View alert configuration

## 6. Set Up Alert Channel (Optional)

To receive automatic alerts in a channel:

```python
# In a Python shell
from chamber_slack.alerts import AlertConfig
import asyncio

async def setup():
    config = AlertConfig("./chamber_bot.db")
    await config.initialize()
    
    # Add your channel
    await config.add_notification_channel(
        channel_id="C12345ABCD",  # Get from Slack channel URL
        channel_name="gpu-alerts",
        alert_types=["all"]  # or specific: ["idle_gpu", "cost_warning", "job_complete"]
    )

asyncio.run(setup())
```

## Docker Deployment (Alternative)

```bash
# Build image
docker build -t chamber-slack-bot .

# Run container
docker run -d \
  --name chamber-bot \
  --env-file .env \
  --restart unless-stopped \
  -v $(pwd)/data:/app/data \
  chamber-slack-bot
```

## Troubleshooting

**Bot doesn't respond to commands:**
- Check that Socket Mode is enabled
- Verify `SLACK_APP_TOKEN` starts with `xapp-`
- Ensure bot is running (check logs)

**"Not authorized" errors:**
- Verify bot token in `.env` is correct
- Check bot scopes are added
- Reinstall app to workspace

**Database errors:**
- Ensure `DATABASE_PATH` directory exists
- Check write permissions

**Mock data only:**
- The bot currently uses mock Chamber API responses
- To integrate real data, update `chamber_client.py` with actual API calls

## Next Steps

1. **Customize alerts** - Use `/chamber-alert` to adjust thresholds
2. **Set up digests** - Configure daily/weekly summaries
3. **Add notification channels** - Route alerts to specific Slack channels
4. **Integrate real Chamber API** - Replace mock data with live metrics

## Development

Run tests:
```bash
pytest tests/
```

Format code:
```bash
black src/ tests/
```

## Support

- 📖 Full docs: See [README.md](README.md)
- 🐛 Issues: [GitHub Issues](https://github.com/your-org/chamber-slack-bot/issues)
- 💬 Chamber Support: support@usechamber.io

---

🚀 Happy monitoring!
