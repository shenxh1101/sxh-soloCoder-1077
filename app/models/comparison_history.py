from datetime import datetime
from app import db


class ComparisonHistory(db.Model):
    __tablename__ = "comparison_history"

    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(255), nullable=True)
    source_a = db.Column(db.Text, nullable=False)
    source_b = db.Column(db.Text, nullable=False)
    diff_result = db.Column(db.JSON, nullable=False)
    has_breaking_changes = db.Column(db.Boolean, default=False)
    breaking_changes_count = db.Column(db.Integer, default=0)
    non_breaking_changes_count = db.Column(db.Integer, default=0)
    total_changes_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    notified = db.Column(db.Boolean, default=False)
    notification_status = db.Column(db.String(50), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "task_name": self.task_name,
            "source_a": self.source_a,
            "source_b": self.source_b,
            "diff_result": self.diff_result,
            "has_breaking_changes": self.has_breaking_changes,
            "breaking_changes_count": self.breaking_changes_count,
            "non_breaking_changes_count": self.non_breaking_changes_count,
            "total_changes_count": self.total_changes_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "notified": self.notified,
            "notification_status": self.notification_status
        }
