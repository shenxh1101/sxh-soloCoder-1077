from flask import Blueprint, request, jsonify
from app import db
from app.models.gate_policy import GatePolicy
from app.api.gate import DEFAULT_GATE_RULES

bp = Blueprint("gate_policy", __name__, url_prefix="/api/gate/policy")


@bp.route("", methods=["GET"])
def list_policies():
    project_name = request.args.get("project_name")
    query = GatePolicy.query
    if project_name:
        query = query.filter_by(project_name=project_name)
    policies = query.order_by(GatePolicy.project_name, GatePolicy.is_default.desc()).all()
    return jsonify([p.to_dict() for p in policies]), 200


@bp.route("/<int:policy_id>", methods=["GET"])
def get_policy(policy_id):
    policy = GatePolicy.query.get(policy_id)
    if not policy:
        return jsonify({"error": "策略不存在"}), 404
    return jsonify(policy.to_dict()), 200


@bp.route("", methods=["POST"])
def create_policy():
    data = request.get_json()
    if not data.get("project_name"):
        return jsonify({"error": "缺少项目名称"}), 400
    if not data.get("name"):
        return jsonify({"error": "缺少策略名称"}), 400
    if not data.get("rules") or not isinstance(data["rules"], list):
        return jsonify({"error": "缺少有效的规则数组"}), 400

    if data.get("is_default"):
        GatePolicy.query.filter_by(project_name=data["project_name"], is_default=True).update({"is_default": False})

    policy = GatePolicy(
        project_name=data["project_name"],
        name=data["name"],
        description=data.get("description", ""),
        rules=data["rules"],
        is_default=data.get("is_default", False)
    )
    db.session.add(policy)
    db.session.commit()
    return jsonify(policy.to_dict()), 201


@bp.route("/<int:policy_id>", methods=["PUT"])
def update_policy(policy_id):
    policy = GatePolicy.query.get(policy_id)
    if not policy:
        return jsonify({"error": "策略不存在"}), 404

    data = request.get_json()
    if data.get("project_name"):
        policy.project_name = data["project_name"]
    if data.get("name"):
        policy.name = data["name"]
    if data.get("description") is not None:
        policy.description = data["description"]
    if data.get("rules") is not None and isinstance(data["rules"], list):
        policy.rules = data["rules"]
    if data.get("is_default") is not None and data["is_default"]:
        GatePolicy.query.filter(
            GatePolicy.project_name == policy.project_name,
            GatePolicy.id != policy_id
        ).update({"is_default": False})
        policy.is_default = True
    elif data.get("is_default") is False:
        policy.is_default = False

    db.session.commit()
    return jsonify(policy.to_dict()), 200


@bp.route("/<int:policy_id>", methods=["DELETE"])
def delete_policy(policy_id):
    policy = GatePolicy.query.get(policy_id)
    if not policy:
        return jsonify({"error": "策略不存在"}), 404
    db.session.delete(policy)
    db.session.commit()
    return jsonify({"message": "策略已删除"}), 200


@bp.route("/default", methods=["GET"])
def get_default_rules():
    return jsonify({
        "default_rules": DEFAULT_GATE_RULES,
        "description": "系统内置的默认门禁规则"
    }), 200
