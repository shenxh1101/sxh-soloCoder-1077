from flask import request, jsonify, current_app
from app.api import api_bp
from app.core.whitelist import WhitelistManager


@api_bp.route("/whitelist", methods=["GET"])
def get_whitelist():
    config = current_app.config["CONFIG"]
    wl = WhitelistManager()
    wl.load_from_config(config)
    return jsonify({
        "success": True,
        "data": wl.get_rules()
    })


@api_bp.route("/whitelist/endpoints", methods=["POST"])
def add_endpoint_rule():
    data = request.get_json()
    if not data or "pattern" not in data:
        return jsonify({"error": "pattern is required"}), 400

    config = current_app.config["CONFIG"]
    wl = WhitelistManager()
    wl.load_from_config(config)
    wl.add_endpoint_rule(data["pattern"])

    config["ignore_rules"]["endpoints"] = wl.rules["endpoints"]

    return jsonify({
        "success": True,
        "message": "Endpoint rule added successfully",
        "data": wl.get_rules()
    })


@api_bp.route("/whitelist/endpoints", methods=["DELETE"])
def remove_endpoint_rule():
    data = request.get_json()
    if not data or "pattern" not in data:
        return jsonify({"error": "pattern is required"}), 400

    config = current_app.config["CONFIG"]
    wl = WhitelistManager()
    wl.load_from_config(config)
    wl.remove_endpoint_rule(data["pattern"])

    config["ignore_rules"]["endpoints"] = wl.rules["endpoints"]

    return jsonify({
        "success": True,
        "message": "Endpoint rule removed successfully",
        "data": wl.get_rules()
    })


@api_bp.route("/whitelist/fields", methods=["POST"])
def add_field_rule():
    data = request.get_json()
    if not data or "pattern" not in data:
        return jsonify({"error": "pattern is required"}), 400

    config = current_app.config["CONFIG"]
    wl = WhitelistManager()
    wl.load_from_config(config)
    wl.add_field_rule(data["pattern"])

    config["ignore_rules"]["fields"] = wl.rules["fields"]

    return jsonify({
        "success": True,
        "message": "Field rule added successfully",
        "data": wl.get_rules()
    })


@api_bp.route("/whitelist/fields", methods=["DELETE"])
def remove_field_rule():
    data = request.get_json()
    if not data or "pattern" not in data:
        return jsonify({"error": "pattern is required"}), 400

    config = current_app.config["CONFIG"]
    wl = WhitelistManager()
    wl.load_from_config(config)
    wl.remove_field_rule(data["pattern"])

    config["ignore_rules"]["fields"] = wl.rules["fields"]

    return jsonify({
        "success": True,
        "message": "Field rule removed successfully",
        "data": wl.get_rules()
    })
