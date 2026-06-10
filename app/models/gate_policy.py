from datetime import datetime
from app import db
import json


class GatePolicy(db.Model):
    __tablename__ = "gate_policy"

    id = db.Column(db.Integer, primary_key=True)
    project_name = db.Column(db.String(255), nullable=False, unique=True, index=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    rules = db.Column(db.JSON, nullable=False)
    is_default = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "project_name": self.project_name,
            "name": self.name,
            "description": self.description,
            "rules": self.rules,
            "is_default": self.is_default,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

    @staticmethod
    def get_by_project(project_name):
        return GatePolicy.query.filter_by(project_name=project_name, is_default=True).first()

    @staticmethod
    def get_default():
        return GatePolicy.query.filter_by(is_default=True).first()

    @staticmethod
    def get_rules_for_project(project_name=None):
        if project_name:
            policy = GatePolicy.get_by_project(project_name)
            if policy:
                return policy.rules
        return None
