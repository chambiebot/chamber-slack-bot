"""Application configuration using pydantic-settings."""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Chamber Slack Bot configuration."""

    # Slack
    slack_bot_token: str = Field(..., description="Slack bot token (xoxb-...)")
    slack_signing_secret: str = Field(..., description="Slack signing secret")
    slack_app_token: str = Field("", description="Slack app token for Socket Mode (xapp-...)")

    # Chamber API
    chamber_api_url: str = Field(
        "https://api.usechamber.io", description="Chamber API base URL"
    )
    chamber_api_key: str = Field("mock-key", description="Chamber API key")

    # Server
    host: str = Field("0.0.0.0", description="Server host")
    port: int = Field(3000, description="Server port")

    # Database
    database_path: str = Field("./chamber_bot.db", description="SQLite database path")

    # Alerts
    alert_check_interval_seconds: int = Field(
        300, description="Alert check interval in seconds"
    )
    digest_hour: int = Field(9, description="Hour to send daily digest (0-23)")
    digest_minute: int = Field(0, description="Minute to send daily digest (0-59)")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}
