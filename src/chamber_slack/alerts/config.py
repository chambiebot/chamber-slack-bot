"""Alert configuration management backed by SQLite."""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiosqlite


class AlertConfig:
    """Manages alert configuration and history stored in SQLite."""

    def __init__(self, db_path: str):
        self.db_path = db_path

    async def initialize(self):
        """Create database tables and seed defaults."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS alert_config (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS alert_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id TEXT NOT NULL,
                    alert_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    message TEXT NOT NULL,
                    details TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    acknowledged BOOLEAN DEFAULT 0
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS notification_channels (
                    channel_id TEXT PRIMARY KEY,
                    channel_name TEXT NOT NULL,
                    alert_types TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.commit()
            await self._set_defaults()

    async def _set_defaults(self):
        defaults = {
            "idle_gpu_alerts_enabled": "true",
            "idle_gpu_threshold_minutes": "30",
            "idle_gpu_utilization_threshold": "20",
            "oom_alerts_enabled": "true",
            "job_completion_alerts_enabled": "true",
            "cost_alerts_enabled": "true",
            "cost_thresholds": "[80, 90, 100]",
            "failure_alerts_enabled": "true",
            "thermal_throttle_alerts_enabled": "true",
            "thermal_throttle_temp_celsius": "85",
            "nvlink_error_alerts_enabled": "true",
            "nvlink_error_threshold": "100",
            "training_stalled_alerts_enabled": "true",
            "training_stall_threshold_minutes": "30",
            "digest_enabled": "true",
            "digest_schedule": "daily",
            "digest_time": "09:00",
        }
        async with aiosqlite.connect(self.db_path) as db:
            for key, value in defaults.items():
                await db.execute(
                    "INSERT OR IGNORE INTO alert_config (key, value) VALUES (?, ?)",
                    (key, value),
                )
            await db.commit()

    async def get_config(self) -> Dict[str, Any]:
        """Get all configuration as a dictionary with parsed types."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT key, value FROM alert_config")
            rows = await cursor.fetchall()

        config: Dict[str, Any] = {}
        for row in rows:
            key = row["key"]
            raw = row["value"]
            if raw.lower() in ("true", "false"):
                config[key] = raw.lower() == "true"
            elif raw.startswith("[") and raw.endswith("]"):
                config[key] = json.loads(raw)
            elif raw.isdigit():
                config[key] = int(raw)
            else:
                config[key] = raw
        return config

    async def get_value(self, key: str, default: Any = None) -> Any:
        """Get a single config value."""
        cfg = await self.get_config()
        return cfg.get(key, default)

    async def set_config(self, key: str, value: str):
        """Set a configuration value."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO alert_config (key, value, updated_at) VALUES (?, ?, ?)",
                (key, value, datetime.now().isoformat()),
            )
            await db.commit()

    async def log_alert(
        self,
        alert_id: str,
        alert_type: str,
        severity: str,
        message: str,
        details: Optional[Dict] = None,
    ):
        """Log an alert to history."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO alert_history
                (alert_id, alert_type, severity, message, details, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    alert_id,
                    alert_type,
                    severity,
                    message,
                    json.dumps(details) if details else None,
                    datetime.now().isoformat(),
                ),
            )
            await db.commit()

    async def get_recent_alerts(self, limit: int = 10) -> List[Dict]:
        """Get recent alerts from history."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM alert_history ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            )
            return [dict(row) for row in await cursor.fetchall()]

    async def get_alerts_by_type(self, alert_type: str, limit: int = 10) -> List[Dict]:
        """Get recent alerts filtered by type."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM alert_history WHERE alert_type = ? ORDER BY timestamp DESC LIMIT ?",
                (alert_type, limit),
            )
            return [dict(row) for row in await cursor.fetchall()]

    async def acknowledge_alert(self, alert_id: str):
        """Mark an alert as acknowledged."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE alert_history SET acknowledged = 1 WHERE alert_id = ?",
                (alert_id,),
            )
            await db.commit()

    async def add_notification_channel(
        self, channel_id: str, channel_name: str, alert_types: List[str]
    ):
        """Add or update a notification channel."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO notification_channels (channel_id, channel_name, alert_types) VALUES (?, ?, ?)",
                (channel_id, channel_name, json.dumps(alert_types)),
            )
            await db.commit()

    async def remove_notification_channel(self, channel_id: str):
        """Remove a notification channel."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM notification_channels WHERE channel_id = ?",
                (channel_id,),
            )
            await db.commit()

    async def get_notification_channels(self) -> Dict[str, List[str]]:
        """Get all notification channels mapped to their alert types."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT channel_id, alert_types FROM notification_channels"
            )
            rows = await cursor.fetchall()
        return {row["channel_id"]: json.loads(row["alert_types"]) for row in rows}
