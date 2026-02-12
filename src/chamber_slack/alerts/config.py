"""Alert configuration management."""

import aiosqlite
from typing import Dict, Any, Optional
from datetime import datetime


class AlertConfig:
    """Manages alert configuration stored in SQLite."""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    async def initialize(self):
        """Initialize the database schema."""
        async with aiosqlite.connect(self.db_path) as db:
            # Alert configuration table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS alert_config (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Alert history table
            await db.execute("""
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
            """)
            
            # Channel configuration (which Slack channels to notify)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS notification_channels (
                    channel_id TEXT PRIMARY KEY,
                    channel_name TEXT NOT NULL,
                    alert_types TEXT NOT NULL,  -- JSON array of alert types
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            await db.commit()
            
            # Set default configuration if not exists
            await self._set_defaults()
    
    async def _set_defaults(self):
        """Set default configuration values."""
        defaults = {
            "idle_gpu_alerts_enabled": "true",
            "idle_gpu_threshold_minutes": "30",
            "idle_gpu_utilization_threshold": "20",
            "job_completion_alerts_enabled": "true",
            "cost_alerts_enabled": "true",
            "cost_thresholds": "[80, 90, 100]",
            "failure_alerts_enabled": "true",
            "digest_enabled": "true",
            "digest_schedule": "daily",
            "digest_time": "09:00"
        }
        
        async with aiosqlite.connect(self.db_path) as db:
            for key, value in defaults.items():
                # Only insert if not exists
                await db.execute("""
                    INSERT OR IGNORE INTO alert_config (key, value)
                    VALUES (?, ?)
                """, (key, value))
            await db.commit()
    
    async def get_config(self) -> Dict[str, Any]:
        """Get all configuration as a dictionary."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT key, value FROM alert_config")
            rows = await cursor.fetchall()
            
            config = {}
            for row in rows:
                key = row["key"]
                value = row["value"]
                
                # Parse values
                if value.lower() in ("true", "false"):
                    config[key] = value.lower() == "true"
                elif value.startswith("[") and value.endswith("]"):
                    # JSON array
                    import json
                    config[key] = json.loads(value)
                elif value.isdigit():
                    config[key] = int(value)
                else:
                    config[key] = value
            
            return config
    
    async def set_config(self, key: str, value: str):
        """Set a configuration value."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO alert_config (key, value, updated_at)
                VALUES (?, ?, ?)
            """, (key, value, datetime.now().isoformat()))
            await db.commit()
    
    async def log_alert(self, alert_id: str, alert_type: str, severity: str,
                       message: str, details: Optional[Dict] = None):
        """Log an alert to history."""
        import json
        
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO alert_history 
                (alert_id, alert_type, severity, message, details, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                alert_id,
                alert_type,
                severity,
                message,
                json.dumps(details) if details else None,
                datetime.now().isoformat()
            ))
            await db.commit()
    
    async def get_recent_alerts(self, limit: int = 10) -> list:
        """Get recent alerts from history."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("""
                SELECT * FROM alert_history
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))
            
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
    
    async def add_notification_channel(self, channel_id: str, channel_name: str,
                                      alert_types: list):
        """Add a channel to receive notifications."""
        import json
        
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO notification_channels
                (channel_id, channel_name, alert_types)
                VALUES (?, ?, ?)
            """, (channel_id, channel_name, json.dumps(alert_types)))
            await db.commit()
    
    async def get_notification_channels(self) -> Dict[str, list]:
        """Get all notification channels and their alert types."""
        import json
        
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("""
                SELECT channel_id, alert_types FROM notification_channels
            """)
            
            rows = await cursor.fetchall()
            return {
                row["channel_id"]: json.loads(row["alert_types"])
                for row in rows
            }
