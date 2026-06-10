from datetime import datetime
from app import db


class PollingTask(db.Model):
    __tablename__ = "polling_tasks"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    source_url = db.Column(db.Text, nullable=False)
    previous_spec_hash = db.Column(db.String(64), nullable=True)
    previous_spec_content = db.Column(db.Text, nullable=True)
    interval_minutes = db.Column(db.Integer, default=60)
    enabled = db.Column(db.Boolean, default=True)
    notify_on_change = db.Column(db.Boolean, default=True)
    notify_channels = db.Column(db.JSON, default=list)
    last_polled_at = db.Column(db.DateTime, nullable=True)
    last_changed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "source_url": self.source_url,
            "previous_spec_hash": self.previous_spec_hash,
            "interval_minutes": self.interval_minutes,
            "enabled": self.enabled,
            "notify_on_change": self.notify_on_change,
            "notify_channels": self.notify_channels,
            "last_polled_at": self.last_polled_at.isoformat() if self.last_polled_at else None,
            "last_changed_at": self.last_changed_at.isoformat() if self.last_changed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }
