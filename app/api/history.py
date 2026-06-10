from flask import request, jsonify
from app import db
from app.api import api_bp
from app.models import ComparisonHistory


@api_bp.route("/history", methods=["GET"])
def list_history():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    task_name = request.args.get("task_name")
    has_breaking = request.args.get("has_breaking")

    query = ComparisonHistory.query

    if task_name:
        query = query.filter(ComparisonHistory.task_name == task_name)

    if has_breaking is not None:
        has_breaking_bool = has_breaking.lower() in ("true", "1", "yes")
        query = query.filter(ComparisonHistory.has_breaking_changes == has_breaking_bool)

    query = query.order_by(ComparisonHistory.created_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        "success": True,
        "data": [h.to_dict() for h in pagination.items],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev
        }
    })


@api_bp.route("/history/<int:history_id>", methods=["GET"])
def get_history(history_id):
    history = ComparisonHistory.query.get(history_id)
    if not history:
        return jsonify({"success": False, "error": "History not found"}), 404

    return jsonify({
        "success": True,
        "data": history.to_dict()
    })


@api_bp.route("/history/<int:history_id>", methods=["DELETE"])
def delete_history(history_id):
    history = ComparisonHistory.query.get(history_id)
    if not history:
        return jsonify({"success": False, "error": "History not found"}), 404

    db.session.delete(history)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "History deleted successfully"
    })
