import json
from flask import request, jsonify, current_app
from app import db
from app.api import api_bp
from app.core.parser import OpenAPIParser
from app.core.comparator import APIComparator
from app.core.assessor import CompatibilityAssessor
from app.core.whitelist import WhitelistManager
from app.core.reporter import ReportGenerator
from app.models import ComparisonHistory


@api_bp.route("/compare", methods=["POST"])
def compare():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Request body is required"}), 400

    source_a = data.get("source_a")
    source_b = data.get("source_b")
    spec_a = data.get("spec_a")
    spec_b = data.get("spec_b")
    save_history = data.get("save_history", True)
    task_name = data.get("task_name")

    if (not source_a or not source_b) and (not spec_a or not spec_b):
        return jsonify({
            "error": "Either (source_a and source_b) or (spec_a and spec_b) must be provided"
        }), 400

    try:
        if spec_a and spec_b:
            input_a = spec_a
            input_b = spec_b
            source_a_str = "inline"
            source_b_str = "inline"
        else:
            input_a = source_a
            input_b = source_b
            source_a_str = source_a
            source_b_str = source_b

        config = current_app.config["CONFIG"]
        whitelist_manager = WhitelistManager()
        whitelist_manager.load_from_config(config)

        custom_ignore = data.get("ignore_rules")
        if custom_ignore:
            wl = WhitelistManager(custom_ignore)
            whitelist_manager.rules = wl.rules

        comparator = APIComparator(input_a, input_b, whitelist_manager=whitelist_manager)
        diff_result = comparator.compare()

        assessor = CompatibilityAssessor()
        assessment = assessor.assess(diff_result)

        response = {
            "success": True,
            "diff_result": diff_result,
            "assessment": assessment
        }

        if save_history:
            summary = diff_result.get("summary", {})
            history = ComparisonHistory(
                task_name=task_name,
                source_a=source_a_str,
                source_b=source_b_str,
                diff_result=diff_result,
                has_breaking_changes=summary.get("has_breaking_changes", False),
                breaking_changes_count=summary.get("breaking_changes", 0),
                non_breaking_changes_count=summary.get("non_breaking_changes", 0),
                total_changes_count=summary.get("total_changes", 0)
            )
            db.session.add(history)
            db.session.commit()
            response["history_id"] = history.id

        return jsonify(response)

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/parse", methods=["POST"])
def parse():
    data = request.get_json()

    if not data or "source" not in data:
        return jsonify({"error": "source is required"}), 400

    try:
        parser = OpenAPIParser(data["source"])
        return jsonify({
            "success": True,
            "version": parser.version,
            "endpoints": parser.get_endpoints(),
            "normalized_spec": parser.get_normalized_spec()
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
