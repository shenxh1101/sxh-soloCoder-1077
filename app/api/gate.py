from flask import request, jsonify, current_app
from app import db
from app.api import api_bp
from app.core.comparator import APIComparator
from app.core.whitelist import WhitelistManager
from app.core.assessor import CompatibilityAssessor
from app.models import ComparisonHistory
from app.models.gate_policy import GatePolicy


DEFAULT_GATE_RULES = [
    {
        "id": "block_request_breaking",
        "description": "拦截请求体的破坏性变更",
        "action": "block",
        "conditions": {
            "breaking": True,
            "is_request_body": True
        }
    },
    {
        "id": "warn_response_field_removal",
        "description": "响应字段删除只警告不拦截",
        "action": "warn",
        "conditions": {
            "type": "field_removed",
            "is_request_body": False
        }
    },
    {
        "id": "block_critical",
        "description": "拦截所有critical级别的变更",
        "action": "block",
        "conditions": {
            "severity": "critical"
        }
    },
    {
        "id": "block_major_request",
        "description": "拦截请求体major级别的破坏性变更",
        "action": "block",
        "conditions": {
            "severity": "major",
            "breaking": True,
            "is_request_body": True
        }
    },
    {
        "id": "allow_all_other",
        "description": "允许其他所有变更",
        "action": "allow",
        "conditions": {}
    }
]


def evaluate_rule(rule, change):
    conditions = rule.get("conditions", {})
    if not conditions:
        return True

    for key, expected_value in conditions.items():
        actual_value = change.get(key)

        if key == "location":
            locations = expected_value if isinstance(expected_value, list) else [expected_value]
            is_match = False
            for loc in locations:
                if loc == "request_body" and change.get("is_request_body"):
                    is_match = True
                elif loc == "response_body" and not change.get("is_request_body") and "field_name" in change:
                    is_match = True
                elif loc == "parameters" and "parameter_in" in change:
                    is_match = True
                elif loc == "endpoint" and change.get("type", "").startswith("endpoint_"):
                    is_match = True
                elif loc == "schema" and "schema" in change and "path" not in change:
                    is_match = True
            if not is_match:
                return False
        else:
            if isinstance(expected_value, list):
                if actual_value not in expected_value:
                    return False
            else:
                if actual_value != expected_value:
                    return False

    return True


def apply_gate_rules(changes, rules=None):
    if rules is None:
        rules = DEFAULT_GATE_RULES

    results = []
    blocked_count = 0
    warned_count = 0

    for change in changes:
        matched_rule = None
        for rule in rules:
            if evaluate_rule(rule, change):
                matched_rule = rule
                break

        if matched_rule is None:
            matched_rule = DEFAULT_GATE_RULES[-1]

        action = matched_rule["action"]
        if action == "block":
            blocked_count += 1
        elif action == "warn":
            warned_count += 1

        change_copy = {k: v for k, v in change.items() if k != "details"}
        results.append({
            "change": change_copy,
            "rule_id": matched_rule["id"],
            "rule_description": matched_rule["description"],
            "action": action,
            "allowed": action != "block"
        })

    return {
        "evaluations": results,
        "blocked_count": blocked_count,
        "warned_count": warned_count,
        "allowed_count": len(changes) - blocked_count
    }


@api_bp.route("/gate/check", methods=["POST"])
def gate_check():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Request body is required"}), 400

    source_a = data.get("source_a")
    source_b = data.get("source_b")
    spec_a = data.get("spec_a")
    spec_b = data.get("spec_b")
    strict_mode = data.get("strict_mode", True)
    max_breaking_changes = data.get("max_breaking_changes", 0)
    allowed_breaking_change_types = data.get("allowed_breaking_change_types", [])
    save_history = data.get("save_history", True)
    task_name = data.get("task_name")
    gate_rules = data.get("gate_rules")
    project_name = data.get("project_name")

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

        summary = diff_result.get("summary", {})
        breaking_changes = assessment.get("breaking_changes", [])

        filtered_breaking = []
        for change in breaking_changes:
            if change.get("type") not in allowed_breaking_change_types:
                filtered_breaking.append(change)

        breaking_count = len(filtered_breaking)

        all_changes = diff_result.get("changes", [])

        effective_rules = gate_rules
        rules_source = "request"
        if effective_rules is None and project_name:
            project_rules = GatePolicy.get_rules_for_project(project_name)
            if project_rules:
                effective_rules = project_rules
                rules_source = f"project:{project_name}"
        if effective_rules is None:
            effective_rules = DEFAULT_GATE_RULES
            rules_source = "system_default"

        gate_evaluation = apply_gate_rules(all_changes, effective_rules)

        passed = gate_evaluation["blocked_count"] == 0
        if not strict_mode:
            passed = passed or breaking_count <= max_breaking_changes

        status_code = 200 if passed else 400

        response = {
            "success": True,
            "passed": passed,
            "status": "allowed" if passed else "blocked",
            "summary": summary,
            "breaking_changes": filtered_breaking,
            "non_breaking_changes": assessment.get("non_breaking_changes", []),
            "risk_assessment": assessment.get("risk_assessment", ""),
            "recommendations": assessment.get("recommendations", []),
            "check_config": {
                "strict_mode": strict_mode,
                "max_breaking_changes": max_breaking_changes,
                "allowed_breaking_change_types": allowed_breaking_change_types,
                "gate_rules": effective_rules,
                "rules_source": rules_source
            },
            "gate_evaluation": {
                "blocked_count": gate_evaluation["blocked_count"],
                "warned_count": gate_evaluation["warned_count"],
                "allowed_count": gate_evaluation["allowed_count"],
                "evaluations": gate_evaluation["evaluations"]
            }
        }

        if save_history:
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

        return jsonify(response), status_code

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "passed": False,
            "status": "error",
            "error": str(e)
        }), 500


@api_bp.route("/gate/health", methods=["GET"])
def gate_health():
    return jsonify({
        "success": True,
        "status": "healthy",
        "service": "API Diff Gate"
    })
