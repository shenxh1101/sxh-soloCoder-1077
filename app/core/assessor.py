class CompatibilityAssessor:
    def __init__(self):
        self.breaking_change_types = {
            "endpoint_removed": {"severity": "critical", "impact": "现有客户端调用会失败"},
            "parameter_removed": {"severity": "major", "impact": "依赖该参数的客户端会失败"},
            "parameter_required_changed": {"severity": "major", "impact": "新增必填参数会导致现有调用失败"},
            "request_body_removed": {"severity": "major", "impact": "依赖请求体的客户端会失败"},
            "request_body_required_changed": {"severity": "major", "impact": "请求体变为必填会导致现有调用失败"},
            "request_body_content_type_removed": {"severity": "major", "impact": "使用该Content-Type的客户端会失败"},
            "response_status_removed": {"severity": "major", "impact": "依赖该状态码的客户端会出错"},
            "response_content_type_removed": {"severity": "major", "impact": "使用该Content-Type的客户端会失败"},
            "field_removed": {"severity": "major", "impact": "依赖该字段的客户端会失败"},
            "field_type_changed": {"severity": "major", "impact": "字段类型变更可能导致解析错误"},
            "field_required_changed": {"severity": "major", "impact": "新增必填字段可能导致验证失败"},
            "schema_ref_changed": {"severity": "major", "impact": "引用模型变更可能导致不兼容"},
            "schema_removed": {"severity": "major", "impact": "删除的模型可能被引用"},
            "enum_changed": {"severity": "major", "impact": "移除枚举值可能导致现有数据无效"},
            "deprecation_changed": {"severity": "info", "impact": "取消弃用标记本身不破坏兼容"},
            "oneOf_option_removed": {"severity": "major", "impact": "移除oneOf选项可能导致现有请求匹配失败"},
            "anyOf_option_removed": {"severity": "major", "impact": "移除anyOf选项可能导致现有请求匹配失败"},
            "allOf_option_removed": {"severity": "major", "impact": "移除allOf选项可能导致字段缺失"},
            "additional_properties_removed": {"severity": "major", "impact": "移除additionalProperties约束可能导致解析行为变化"},
            "additional_properties_changed": {"severity": "major", "impact": "additionalProperties类型变更可能导致解析错误"},
            "additional_properties_type_changed": {"severity": "major", "impact": "additionalProperties类型变更可能导致解析错误"},
        }

        self.non_breaking_change_types = {
            "endpoint_added": {"severity": "minor", "impact": "新增接口不影响现有客户端"},
            "parameter_added": {"severity": "minor", "impact": "新增可选参数不影响现有客户端"},
            "parameter_deprecated_changed": {"severity": "minor", "impact": "参数弃用只是警告，不影响使用"},
            "request_body_added": {"severity": "minor", "impact": "新增可选请求体不影响现有客户端"},
            "request_body_content_type_added": {"severity": "minor", "impact": "新增Content-Type不影响现有客户端"},
            "response_status_added": {"severity": "minor", "impact": "新增状态码不影响现有客户端"},
            "response_content_type_added": {"severity": "minor", "impact": "新增Content-Type不影响现有客户端"},
            "field_added": {"severity": "minor", "impact": "新增可选字段不影响现有客户端"},
            "field_format_changed": {"severity": "minor", "impact": "格式变更通常不影响兼容性"},
            "schema_added": {"severity": "minor", "impact": "新增模型不影响现有客户端"},
            "oneOf_option_added": {"severity": "minor", "impact": "新增oneOf选项不影响现有请求"},
            "anyOf_option_added": {"severity": "minor", "impact": "新增anyOf选项不影响现有请求"},
            "allOf_option_added": {"severity": "minor", "impact": "新增allOf选项不影响现有请求"},
            "additional_properties_added": {"severity": "minor", "impact": "新增additionalProperties约束不影响现有请求"},
        }

    def assess(self, diff_result):
        result = {
            "summary": diff_result.get("summary", {}),
            "breaking_changes": [],
            "non_breaking_changes": [],
            "risk_assessment": "",
            "recommendations": []
        }

        for change in diff_result.get("changes", []):
            is_breaking = change.get("breaking", False)

            if change.get("type") == "field_added" and change.get("required", False):
                if change.get("is_request_body", False):
                    is_breaking = True
                    change["breaking"] = True
                    change["severity"] = "major"

            if change.get("type") == "field_required_changed" and change.get("new_value", False):
                if change.get("is_request_body", False):
                    is_breaking = True
                    change["breaking"] = True
                    change["severity"] = "major"

            if is_breaking:
                assessed = self._assess_breaking_change(change)
                result["breaking_changes"].append(assessed)
            else:
                assessed = self._assess_non_breaking_change(change)
                result["non_breaking_changes"].append(assessed)

        result["risk_assessment"] = self._generate_risk_assessment(result)
        result["recommendations"] = self._generate_recommendations(result)

        return result

    def _assess_breaking_change(self, change):
        change_type = change.get("type")
        info = self.breaking_change_types.get(change_type, {
            "severity": change.get("severity", "major"),
            "impact": "可能破坏兼容性"
        })

        impact = info.get("impact", "")

        if change_type == "field_added" and change.get("is_request_body") and change.get("required"):
            impact = "请求体新增必填字段会导致缺少该字段的现有请求失败"
        elif change_type == "field_required_changed" and change.get("is_request_body") and change.get("new_value"):
            impact = "请求体字段变为必填会导致缺少该字段的现有请求失败"

        return {
            **change,
            "severity": info.get("severity", change.get("severity", "major")),
            "impact": impact,
            "compatibility": "breaking"
        }

    def _assess_non_breaking_change(self, change):
        change_type = change.get("type")
        info = self.non_breaking_change_types.get(change_type, {
            "severity": change.get("severity", "minor"),
            "impact": "不影响现有兼容性"
        })

        impact = info.get("impact", "")

        if change_type == "field_added" and not change.get("is_request_body") and change.get("required"):
            impact = "响应模型新增必填字段不影响现有客户端（客户端会忽略多余字段）"
        elif change_type == "field_required_changed" and not change.get("is_request_body") and change.get("new_value"):
            impact = "响应模型字段变为必填不影响现有客户端（客户端会忽略多余字段）"

        return {
            **change,
            "severity": info.get("severity", change.get("severity", "minor")),
            "impact": impact,
            "compatibility": "non_breaking"
        }

    def _generate_risk_assessment(self, result):
        breaking_count = len(result["breaking_changes"])
        critical_count = sum(1 for c in result["breaking_changes"] if c.get("severity") == "critical")
        major_count = sum(1 for c in result["breaking_changes"] if c.get("severity") == "major")

        if breaking_count == 0:
            return "低风险：没有检测到破坏性变更，API保持向后兼容。"
        elif critical_count > 0:
            return f"极高风险：检测到 {critical_count} 个严重破坏性变更（删除接口等），" \
                   f"{major_count} 个重要破坏性变更，强烈建议在发布前进行充分沟通和版本控制。"
        elif major_count >= 5:
            return f"高风险：检测到 {major_count} 个重要破坏性变更，" \
                   f"可能影响多个客户端，建议分阶段发布或提供迁移指南。"
        elif major_count >= 1:
            return f"中风险：检测到 {major_count} 个破坏性变更，" \
                   f"建议通知受影响的团队并提供升级文档。"
        else:
            return "低风险：存在少量破坏性变更，影响范围有限。"

    def _generate_recommendations(self, result):
        recommendations = []
        breaking_changes = result["breaking_changes"]

        has_endpoint_removal = any(c["type"] == "endpoint_removed" for c in breaking_changes)
        if has_endpoint_removal:
            recommendations.append(
                "删除接口前建议至少保留一个版本的过渡期，并在文档中明确标注弃用时间。"
            )

        has_required_addition = any(
            c["type"] in ["parameter_required_changed", "field_required_changed", "request_body_required_changed"]
            and c.get("new_value") is True
            for c in breaking_changes
        )
        if has_required_addition:
            recommendations.append(
                "新增必填参数或字段时，建议设置默认值或在新版本中逐步推进。"
            )

        has_field_type_change = any(c["type"] == "field_type_changed" for c in breaking_changes)
        if has_field_type_change:
            recommendations.append(
                "字段类型变更时，建议同时兼容旧类型，或提供版本化的API。"
            )

        if len(breaking_changes) > 0:
            recommendations.append("建议在CI/CD流程中增加API兼容性检查门禁。")
            recommendations.append("破坏性变更建议升级主版本号（遵循语义化版本规范）。")

        if not recommendations:
            recommendations.append("继续保持良好的API设计规范。")

        return recommendations
