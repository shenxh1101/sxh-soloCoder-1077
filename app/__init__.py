import os
import yaml
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from apscheduler.schedulers.background import BackgroundScheduler

db = SQLAlchemy()
scheduler = BackgroundScheduler(timezone="Asia/Shanghai")


def load_config(config_path=None):
    if config_path is None:
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config.yaml"
        )
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _resolve_database_url(url, project_root):
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        relative_path = url.replace("sqlite:///", "")
        absolute_path = os.path.join(project_root, relative_path)
        os.makedirs(os.path.dirname(absolute_path), exist_ok=True)
        return f"sqlite:///{absolute_path}"
    return url


def create_app(config_path=None):
    app = Flask(__name__)
    config = load_config(config_path)

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db_url = _resolve_database_url(config["database"]["url"], project_root)

    app.config["SQLALCHEMY_DATABASE_URI"] = db_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["CONFIG"] = config

    db.init_app(app)

    from app.models import ComparisonHistory, PollingTask, GatePolicy
    with app.app_context():
        db.create_all()

    from app.api import api_bp
    app.register_blueprint(api_bp, url_prefix="/api")

    from app.api.gate_policy import bp as gate_policy_bp
    app.register_blueprint(gate_policy_bp)

    if config["scheduler"]["enabled"]:
        from app.core.poller import setup_scheduler
        setup_scheduler(app, scheduler)
        scheduler.start()

    return app, config
