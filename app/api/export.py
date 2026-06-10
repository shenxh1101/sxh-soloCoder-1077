from flask import request, jsonify, current_app, make_response
from app import db
from app.api import api_bp
from app.core.reporter import ReportGenerator
from app.core.comparator import APIComparator
from app.core.whitelist import WhitelistManager
from app.models import ComparisonHistory


@api_bp.route("/export/markdown", methods=["POST"])
def export_markdown():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Request body is required"}), 400

    diff_result = data.get("diff_result")
    history_id = data.get("history_id")
    source_a = data.get("source_a")
    source_b = data.get("source_b")
    include_details = data.get("include_details", True)

    try:
        if not diff_result and not history_id and not (source_a and source_b):
            return jsonify({
                "error": "Either diff_result, history_id, or (source_a and source_b) must be provided"
            }), 400

        if not diff_result and history_id:
            history = ComparisonHistory.query.get(history_id)
            if not history:
                return jsonify({"success": False, "error": "History not found"}), 404
            diff_result = history.diff_result

        if not diff_result and source_a and source_b:
            config = current_app.config["CONFIG"]
            whitelist_manager = WhitelistManager()
            whitelist_manager.load_from_config(config)

            custom_ignore = data.get("ignore_rules")
            if custom_ignore:
                wl = WhitelistManager(custom_ignore)
                whitelist_manager.rules = wl.rules

            comparator = APIComparator(source_a, source_b, whitelist_manager=whitelist_manager)
            diff_result = comparator.compare()

        reporter = ReportGenerator()
        markdown_content = reporter.generate_markdown(diff_result, include_details)

        if data.get("download", False):
            response = make_response(markdown_content)
            response.headers["Content-Type"] = "text/markdown; charset=utf-8"
            response.headers["Content-Disposition"] = "attachment; filename=api_diff_report.md"
            return response

        return jsonify({
            "success": True,
            "format": "markdown",
            "content": markdown_content
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/export/html", methods=["POST"])
def export_html():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Request body is required"}), 400

    diff_result = data.get("diff_result")
    history_id = data.get("history_id")
    source_a = data.get("source_a")
    source_b = data.get("source_b")
    include_details = data.get("include_details", True)

    try:
        if not diff_result and not history_id and not (source_a and source_b):
            return jsonify({
                "error": "Either diff_result, history_id, or (source_a and source_b) must be provided"
            }), 400

        if not diff_result and history_id:
            history = ComparisonHistory.query.get(history_id)
            if not history:
                return jsonify({"success": False, "error": "History not found"}), 404
            diff_result = history.diff_result

        if not diff_result and source_a and source_b:
            config = current_app.config["CONFIG"]
            whitelist_manager = WhitelistManager()
            whitelist_manager.load_from_config(config)

            custom_ignore = data.get("ignore_rules")
            if custom_ignore:
                wl = WhitelistManager(custom_ignore)
                whitelist_manager.rules = wl.rules

            comparator = APIComparator(source_a, source_b, whitelist_manager=whitelist_manager)
            diff_result = comparator.compare()

        reporter = ReportGenerator()
        html_content = reporter.generate_html(diff_result, include_details)

        if data.get("download", False):
            response = make_response(html_content)
            response.headers["Content-Type"] = "text/html; charset=utf-8"
            response.headers["Content-Disposition"] = "attachment; filename=api_diff_report.html"
            return response

        return jsonify({
            "success": True,
            "format": "html",
            "content": html_content
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/export/json", methods=["POST"])
def export_json():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Request body is required"}), 400

    diff_result = data.get("diff_result")
    history_id = data.get("history_id")
    source_a = data.get("source_a")
    source_b = data.get("source_b")

    try:
        if not diff_result and not history_id and not (source_a and source_b):
            return jsonify({
                "error": "Either diff_result, history_id, or (source_a and source_b) must be provided"
            }), 400

        if not diff_result and history_id:
            history = ComparisonHistory.query.get(history_id)
            if not history:
                return jsonify({"success": False, "error": "History not found"}), 404
            diff_result = history.diff_result

        if not diff_result and source_a and source_b:
            config = current_app.config["CONFIG"]
            whitelist_manager = WhitelistManager()
            whitelist_manager.load_from_config(config)

            custom_ignore = data.get("ignore_rules")
            if custom_ignore:
                wl = WhitelistManager(custom_ignore)
                whitelist_manager.rules = wl.rules

            comparator = APIComparator(source_a, source_b, whitelist_manager=whitelist_manager)
            diff_result = comparator.compare()

        reporter = ReportGenerator()
        json_result = reporter.generate_json(diff_result)

        if data.get("download", False):
            response = make_response(jsonify(json_result).data)
            response.headers["Content-Type"] = "application/json; charset=utf-8"
            response.headers["Content-Disposition"] = "attachment; filename=api_diff_report.json"
            return response

        return jsonify({
            "success": True,
            "format": "json",
            "content": json_result
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/history/<int:history_id>/export/<format>", methods=["GET"])
def export_history(history_id, format):
    if format not in ["markdown", "html", "json"]:
        return jsonify({"error": "Unsupported format. Use markdown, html, or json"}), 400

    history = ComparisonHistory.query.get(history_id)
    if not history:
        return jsonify({"success": False, "error": "History not found"}), 404

    include_details = request.args.get("include_details", "true").lower() in ("true", "1", "yes")
    download = request.args.get("download", "true").lower() in ("true", "1", "yes")

    try:
        reporter = ReportGenerator()
        diff_result = history.diff_result

        if format == "markdown":
            content = reporter.generate_markdown(diff_result, include_details)
            content_type = "text/markdown"
            filename = f"api_diff_report_{history_id}.md"
        elif format == "html":
            content = reporter.generate_html(diff_result, include_details)
            content_type = "text/html"
            filename = f"api_diff_report_{history_id}.html"
        else:
            content = reporter.generate_json(diff_result)
            content_type = "application/json"
            filename = f"api_diff_report_{history_id}.json"

        if download:
            if format == "json":
                import json as json_lib
                response = make_response(json_lib.dumps(content, ensure_ascii=False, indent=2))
            else:
                response = make_response(content)
            response.headers["Content-Type"] = f"{content_type}; charset=utf-8"
            response.headers["Content-Disposition"] = f"attachment; filename={filename}"
            return response

        return jsonify({
            "success": True,
            "format": format,
            "content": content
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
