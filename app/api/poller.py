from flask import request, jsonify, current_app
from app import db
from app.api import api_bp
from app.models import PollingTask
from app.core.poller import Poller


@api_bp.route("/polling-tasks", methods=["GET"])
def list_polling_tasks():
    tasks = PollingTask.query.order_by(PollingTask.created_at.desc()).all()
    return jsonify({
        "success": True,
        "data": [t.to_dict() for t in tasks]
    })


@api_bp.route("/polling-tasks", methods=["POST"])
def create_polling_task():
    data = request.get_json()

    required_fields = ["name", "source_url"]
    for field in required_fields:
        if field not in data:
            return jsonify({"error": f"{field} is required"}), 400

    existing = PollingTask.query.filter_by(name=data["name"]).first()
    if existing:
        return jsonify({"error": "Task with this name already exists"}), 400

    task = PollingTask(
        name=data["name"],
        description=data.get("description", ""),
        source_url=data["source_url"],
        interval_minutes=data.get("interval_minutes", 60),
        enabled=data.get("enabled", True),
        notify_on_change=data.get("notify_on_change", True),
        notify_channels=data.get("notify_channels", [])
    )

    db.session.add(task)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Polling task created successfully",
        "data": task.to_dict()
    }), 201


@api_bp.route("/polling-tasks/<int:task_id>", methods=["GET"])
def get_polling_task(task_id):
    task = PollingTask.query.get(task_id)
    if not task:
        return jsonify({"success": False, "error": "Task not found"}), 404

    return jsonify({
        "success": True,
        "data": task.to_dict()
    })


@api_bp.route("/polling-tasks/<int:task_id>", methods=["PUT"])
def update_polling_task(task_id):
    task = PollingTask.query.get(task_id)
    if not task:
        return jsonify({"success": False, "error": "Task not found"}), 404

    data = request.get_json()

    if "name" in data:
        existing = PollingTask.query.filter(
            PollingTask.name == data["name"],
            PollingTask.id != task_id
        ).first()
        if existing:
            return jsonify({"error": "Task with this name already exists"}), 400
        task.name = data["name"]

    if "description" in data:
        task.description = data["description"]
    if "source_url" in data:
        task.source_url = data["source_url"]
    if "interval_minutes" in data:
        task.interval_minutes = data["interval_minutes"]
    if "enabled" in data:
        task.enabled = data["enabled"]
    if "notify_on_change" in data:
        task.notify_on_change = data["notify_on_change"]
    if "notify_channels" in data:
        task.notify_channels = data["notify_channels"]

    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Polling task updated successfully",
        "data": task.to_dict()
    })


@api_bp.route("/polling-tasks/<int:task_id>", methods=["DELETE"])
def delete_polling_task(task_id):
    task = PollingTask.query.get(task_id)
    if not task:
        return jsonify({"success": False, "error": "Task not found"}), 404

    db.session.delete(task)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Polling task deleted successfully"
    })


@api_bp.route("/polling-tasks/<int:task_id>/trigger", methods=["POST"])
def trigger_polling_task(task_id):
    task = PollingTask.query.get(task_id)
    if not task:
        return jsonify({"success": False, "error": "Task not found"}), 404

    config = current_app.config["CONFIG"]
    poller = Poller(current_app._get_current_object(), config)
    result = poller.poll_task(task_id)

    return jsonify({
        "success": True,
        "result": result
    })


@api_bp.route("/polling-tasks/trigger-all", methods=["POST"])
def trigger_all_polling_tasks():
    config = current_app.config["CONFIG"]
    poller = Poller(current_app._get_current_object(), config)
    results = poller.poll_all_tasks()

    return jsonify({
        "success": True,
        "results": results
    })
