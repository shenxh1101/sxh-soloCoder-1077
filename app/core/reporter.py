import json
from datetime import datetime
from app.core.assessor import CompatibilityAssessor


class ReportGenerator:
    def __init__(self):
        self.assessor = CompatibilityAssessor()

    def generate_markdown(self, diff_result, include_details=True):
        assessed = self.assessor.assess(diff_result)
        summary = diff_result.get("summary", {})
        info = diff_result.get("info", {})
        impact_summary = diff_result.get("impact_summary", {})

        lines = []

        lines.append(f"# API 差异对比报告")
        lines.append("")
        lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")
        lines.append(f"**基准版本**: {info.get('title_a', 'N/A')} v{info.get('version_a', 'N/A')}")
        lines.append(f"**对比版本**: {info.get('title_b', 'N/A')} v{info.get('version_b', 'N/A')}")
        lines.append("")

        lines.append("## 概览")
        lines.append("")
        lines.append("| 指标 | 数量 |")
        lines.append("|------|------|")
        lines.append(f"| 总变更数 | {summary.get('total_changes', 0)} |")
        lines.append(f"| 破坏性变更 | {summary.get('breaking_changes', 0)} |")
        lines.append(f"| 非破坏性变更 | {summary.get('non_breaking_changes', 0)} |")
        lines.append(f"| 新增接口 | {summary.get('total_endpoints', {}).get('added', 0)} |")
        lines.append(f"| 删除接口 | {summary.get('total_endpoints', {}).get('removed', 0)} |")
        lines.append(f"| 修改接口 | {summary.get('total_endpoints', {}).get('modified', 0)} |")
        lines.append(f"| 新增模型 | {summary.get('total_schemas', {}).get('added', 0)} |")
        lines.append(f"| 删除模型 | {summary.get('total_schemas', {}).get('removed', 0)} |")
        lines.append(f"| 修改模型 | {summary.get('total_schemas', {}).get('modified', 0)} |")
        lines.append("")

        lines.append("## 影响面摘要")
        lines.append("")

        by_endpoint = impact_summary.get("by_endpoint", {})
        if by_endpoint:
            lines.append("### 按接口统计")
            lines.append("")
            lines.append("| 接口 | 参数破坏性 | 请求破坏性 | 响应破坏性 | 总计 |")
            lines.append("|------|-----------|-----------|-----------|------|")
            for key, data in by_endpoint.items():
                lines.append(f"| `{data['method']}` {data['path']} | {data.get('parameter_breaking_fields', 0)} | {data['request_breaking_fields']} | {data['response_breaking_fields']} | {data['total_breaking_fields']} |")
            lines.append("")

            for key, data in by_endpoint.items():
                lines.append(f"#### `{data['method']}` {data['path']}")
                lines.append("")
                lines.append("| 字段 | 类型 | 位置 | 参数位置 | 严重程度 | 描述 |")
                lines.append("|------|------|------|---------|---------|------|")
                for field in data["fields"]:
                    param_in = field.get("parameter_in", "-")
                    if param_in is None:
                        param_in = "-"
                    lines.append(f"| `{field['field_name']}` | {field['type']} | {field['location']} | {param_in} | {field['severity']} | {field['description']} |")
                lines.append("")

        by_schema = impact_summary.get("by_schema", {})
        if by_schema:
            lines.append("### 按模型统计")
            lines.append("")
            lines.append("| 模型 | 破坏性字段数 |")
            lines.append("|------|-------------|")
            for schema_name, data in by_schema.items():
                lines.append(f"| `{schema_name}` | {data['breaking_fields']} |")
            lines.append("")

            for schema_name, data in by_schema.items():
                lines.append(f"#### 模型: `{schema_name}`")
                lines.append("")
                lines.append("| 字段 | 类型 | 严重程度 | 描述 |")
                lines.append("|------|------|---------|------|")
                for field in data["fields"]:
                    lines.append(f"| `{field['field_name']}` | {field['type']} | {field['severity']} | {field['description']} |")
                lines.append("")

        lines.append("## 风险评估")
        lines.append("")
        lines.append(f"⚠️ **{assessed['risk_assessment']}**")
        lines.append("")

        if assessed['recommendations']:
            lines.append("## 建议")
            lines.append("")
            for rec in assessed['recommendations']:
                lines.append(f"- {rec}")
            lines.append("")

        if assessed['breaking_changes']:
            lines.append("## 🔴 破坏性变更")
            lines.append("")
            for change in assessed['breaking_changes']:
                lines.append(self._format_change_markdown(change, include_details))
            lines.append("")

        if assessed['non_breaking_changes']:
            lines.append("## 🟢 非破坏性变更")
            lines.append("")
            for change in assessed['non_breaking_changes']:
                lines.append(self._format_change_markdown(change, include_details))
            lines.append("")

        endpoints_added = diff_result.get("endpoints", {}).get("added", [])
        if endpoints_added:
            lines.append("## 新增接口")
            lines.append("")
            for ep in endpoints_added:
                lines.append(f"- `{ep['method']}` {ep['path']}")
            lines.append("")

        endpoints_removed = diff_result.get("endpoints", {}).get("removed", [])
        if endpoints_removed:
            lines.append("## 删除接口")
            lines.append("")
            for ep in endpoints_removed:
                lines.append(f"- `{ep['method']}` {ep['path']}")
            lines.append("")

        return "\n".join(lines)

    def _format_change_markdown(self, change, include_details=True):
        severity_icon = {
            "critical": "🔴",
            "major": "🟠",
            "minor": "🟡",
            "info": "🔵"
        }.get(change.get("severity", "minor"), "⚪")

        location = ""
        if change.get("method") and change.get("path"):
            location = f"`{change['method']}` {change['path']}"
        elif change.get("schema"):
            location = f"模型: `{change['schema']}`"

        lines = []
        lines.append(f"### {severity_icon} {change.get('description', '变更')}")
        lines.append("")
        if location:
            lines.append(f"**位置**: {location}")
        lines.append(f"**类型**: {change.get('type', '')}")
        lines.append(f"**影响**: {change.get('impact', '')}")

        if include_details:
            if "old_value" in change and "new_value" in change:
                lines.append("")
                lines.append("**变更详情**:")
                lines.append("")
                lines.append(f"- 原值: `{change['old_value']}`")
                lines.append(f"- 新值: `{change['new_value']}`")

            if "parameter_name" in change:
                lines.append(f"**参数**: `{change.get('parameter_in', '')}`.`{change.get('parameter_name', '')}`")

            if "field_name" in change:
                lines.append(f"**字段**: `{change.get('field_name', '')}`")

            if "composite_type" in change:
                ct = change.get("composite_type", "")
                if change.get("ref_name"):
                    lines.append(f"**复合结构**: `{ct}` (引用模型: `{change.get('ref_name')}`)")
                elif change.get("schema_id"):
                    lines.append(f"**复合结构**: `{ct}` (模式: `{change.get('schema_id')}`)")
                else:
                    lines.append(f"**复合结构**: `{ct}`")

            if "field_path" in change:
                lines.append(f"**字段路径**: `{change.get('field_path', '')}`")

            if "status_code" in change:
                lines.append(f"**状态码**: `{change.get('status_code', '')}`")

            if change.get("added_values"):
                lines.append(f"**新增值**: {change.get('added_values', [])}")

            if change.get("removed_values"):
                lines.append(f"**移除值**: {change.get('removed_values', [])}")

        lines.append("")
        return "\n".join(lines)

    def generate_html(self, diff_result, include_details=True):
        assessed = self.assessor.assess(diff_result)
        summary = diff_result.get("summary", {})
        info = diff_result.get("info", {})

        html_template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>API 差异对比报告</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            max-width: 1000px;
            margin: 0 auto;
            padding: 20px;
            color: #333;
            line-height: 1.6;
        }}
        h1, h2, h3 {{ color: #2c3e50; }}
        h1 {{ border-bottom: 3px solid #3498db; padding-bottom: 10px; }}
        h2 {{ border-bottom: 2px solid #ecf0f1; padding-bottom: 8px; margin-top: 30px; }}
        .info-box {{
            background: #f8f9fa;
            border-left: 4px solid #3498db;
            padding: 15px;
            margin: 20px 0;
            border-radius: 0 4px 4px 0;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background: #f8f9fa;
            font-weight: 600;
        }}
        .change-item {{
            padding: 15px;
            margin: 10px 0;
            border-radius: 4px;
            border-left: 4px solid;
        }}
        .breaking {{ background: #fff5f5; border-color: #e74c3c; }}
        .non-breaking {{ background: #f0fff4; border-color: #27ae60; }}
        .severity-critical {{ border-left-color: #e74c3c; }}
        .severity-major {{ border-left-color: #f39c12; }}
        .severity-minor {{ border-left-color: #3498db; }}
        .severity-info {{ border-left-color: #9b59b6; }}
        .badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 3px;
            font-size: 12px;
            font-weight: 600;
            margin-right: 8px;
        }}
        .badge-breaking {{ background: #e74c3c; color: white; }}
        .badge-non-breaking {{ background: #27ae60; color: white; }}
        .badge-critical {{ background: #e74c3c; color: white; }}
        .badge-major {{ background: #f39c12; color: white; }}
        .badge-minor {{ background: #3498db; color: white; }}
        .badge-info {{ background: #9b59b6; color: white; }}
        code {{
            background: #f8f9fa;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: Consolas, Monaco, monospace;
            font-size: 90%;
        }}
        .risk-high {{ background: #ffebee; color: #c62828; padding: 10px; border-radius: 4px; }}
        .risk-medium {{ background: #fff8e1; color: #f57f17; padding: 10px; border-radius: 4px; }}
        .risk-low {{ background: #e8f5e9; color: #2e7d32; padding: 10px; border-radius: 4px; }}
        ul.recommendations {{
            background: #e3f2fd;
            padding: 15px 15px 15px 35px;
            border-radius: 4px;
        }}
        ul.recommendations li {{ margin: 5px 0; }}
        .details {{
            margin-top: 10px;
            padding-top: 10px;
            border-top: 1px dashed #ddd;
            font-size: 90%;
            color: #666;
        }}
    </style>
</head>
<body>
    <h1>🔍 API 差异对比报告</h1>

    <div class="info-box">
        <p><strong>生成时间:</strong> {generated_at}</p>
        <p><strong>基准版本:</strong> {title_a} v{version_a}</p>
        <p><strong>对比版本:</strong> {title_b} v{version_b}</p>
    </div>

    <h2>📊 概览</h2>
    <table>
        <tr><th>指标</th><th>数量</th></tr>
        <tr><td>总变更数</td><td><strong>{total_changes}</strong></td></tr>
        <tr><td>破坏性变更</td><td><span class="badge badge-breaking">{breaking_changes}</span></td></tr>
        <tr><td>非破坏性变更</td><td><span class="badge badge-non-breaking">{non_breaking_changes}</span></td></tr>
        <tr><td>新增接口</td><td>{endpoints_added}</td></tr>
        <tr><td>删除接口</td><td>{endpoints_removed}</td></tr>
        <tr><td>修改接口</td><td>{endpoints_modified}</td></tr>
        <tr><td>新增模型</td><td>{schemas_added}</td></tr>
        <tr><td>删除模型</td><td>{schemas_removed}</td></tr>
        <tr><td>修改模型</td><td>{schemas_modified}</td></tr>
    </table>

    {impact_summary_html}

    <h2>⚠️ 风险评估</h2>
    <div class="{risk_class}">
        <strong>{risk_assessment}</strong>
    </div>

    {recommendations_html}

    {breaking_changes_html}

    {non_breaking_changes_html}

    {endpoints_html}
</body>
</html>"""

        risk_class = "risk-low"
        breaking_count = len(assessed["breaking_changes"])
        critical_count = sum(1 for c in assessed["breaking_changes"] if c.get("severity") == "critical")
        major_count = sum(1 for c in assessed["breaking_changes"] if c.get("severity") == "major")

        if critical_count > 0:
            risk_class = "risk-high"
        elif major_count >= 3:
            risk_class = "risk-high"
        elif major_count >= 1:
            risk_class = "risk-medium"

        rec_html = ""
        if assessed["recommendations"]:
            rec_html = "<h2>💡 建议</h2><ul class='recommendations'>"
            for rec in assessed["recommendations"]:
                rec_html += f"<li>{rec}</li>"
            rec_html += "</ul>"

        breaking_html = ""
        if assessed["breaking_changes"]:
            breaking_html = "<h2>🔴 破坏性变更</h2>"
            for change in assessed["breaking_changes"]:
                breaking_html += self._format_change_html(change, "breaking", include_details)

        non_breaking_html = ""
        if assessed["non_breaking_changes"]:
            non_breaking_html = "<h2>🟢 非破坏性变更</h2>"
            for change in assessed["non_breaking_changes"]:
                non_breaking_html += self._format_change_html(change, "non-breaking", include_details)

        impact_summary = diff_result.get("impact_summary", {})
        impact_summary_html = "<h2>📈 影响面摘要</h2>"

        by_endpoint = impact_summary.get("by_endpoint", {})
        if by_endpoint:
            impact_summary_html += "<h3>按接口统计</h3><table>"
            impact_summary_html += "<tr><th>接口</th><th>参数破坏性</th><th>请求破坏性</th><th>响应破坏性</th><th>总计</th></tr>"
            for key, data in by_endpoint.items():
                impact_summary_html += f"<tr><td><code>{data['method']}</code> {data['path']}</td><td>{data.get('parameter_breaking_fields', 0)}</td><td>{data['request_breaking_fields']}</td><td>{data['response_breaking_fields']}</td><td><strong>{data['total_breaking_fields']}</strong></td></tr>"
            impact_summary_html += "</table>"

            for key, data in by_endpoint.items():
                impact_summary_html += f"<h4><code>{data['method']}</code> {data['path']}</h4><table>"
                impact_summary_html += "<tr><th>字段</th><th>类型</th><th>位置</th><th>参数位置</th><th>严重程度</th><th>描述</th></tr>"
                for field in data["fields"]:
                    param_in = field.get("parameter_in", "-")
                    if param_in is None:
                        param_in = "-"
                    impact_summary_html += f"<tr><td><code>{field['field_name']}</code></td><td>{field['type']}</td><td>{field['location']}</td><td>{param_in}</td><td><span class='badge badge-{field['severity']}'>{field['severity']}</span></td><td>{field['description']}</td></tr>"
                impact_summary_html += "</table>"

        by_schema = impact_summary.get("by_schema", {})
        if by_schema:
            impact_summary_html += "<h3>按模型统计</h3><table>"
            impact_summary_html += "<tr><th>模型</th><th>破坏性字段数</th></tr>"
            for schema_name, data in by_schema.items():
                impact_summary_html += f"<tr><td><code>{schema_name}</code></td><td><strong>{data['breaking_fields']}</strong></td></tr>"
            impact_summary_html += "</table>"

            for schema_name, data in by_schema.items():
                impact_summary_html += f"<h4>模型: <code>{schema_name}</code></h4><table>"
                impact_summary_html += "<tr><th>字段</th><th>类型</th><th>严重程度</th><th>描述</th></tr>"
                for field in data["fields"]:
                    impact_summary_html += f"<tr><td><code>{field['field_name']}</code></td><td>{field['type']}</td><td><span class='badge badge-{field['severity']}'>{field['severity']}</span></td><td>{field['description']}</td></tr>"
                impact_summary_html += "</table>"

        if not by_endpoint and not by_schema:
            impact_summary_html += "<p>无破坏性变更</p>"

        endpoints_html = ""
        endpoints_added = diff_result.get("endpoints", {}).get("added", [])
        endpoints_removed = diff_result.get("endpoints", {}).get("removed", [])

        if endpoints_added or endpoints_removed:
            endpoints_html = "<h2>📋 接口变更列表</h2>"
            if endpoints_added:
                endpoints_html += "<h3>✅ 新增接口</h3><ul>"
                for ep in endpoints_added:
                    endpoints_html += f"<li><code>{ep['method']}</code> {ep['path']}</li>"
                endpoints_html += "</ul>"
            if endpoints_removed:
                endpoints_html += "<h3>❌ 删除接口</h3><ul>"
                for ep in endpoints_removed:
                    endpoints_html += f"<li><code>{ep['method']}</code> {ep['path']}</li>"
                endpoints_html += "</ul>"

        return html_template.format(
            generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            title_a=info.get('title_a', 'N/A'),
            version_a=info.get('version_a', 'N/A'),
            title_b=info.get('title_b', 'N/A'),
            version_b=info.get('version_b', 'N/A'),
            total_changes=summary.get('total_changes', 0),
            breaking_changes=summary.get('breaking_changes', 0),
            non_breaking_changes=summary.get('non_breaking_changes', 0),
            endpoints_added=summary.get('total_endpoints', {}).get('added', 0),
            endpoints_removed=summary.get('total_endpoints', {}).get('removed', 0),
            endpoints_modified=summary.get('total_endpoints', {}).get('modified', 0),
            schemas_added=summary.get('total_schemas', {}).get('added', 0),
            schemas_removed=summary.get('total_schemas', {}).get('removed', 0),
            schemas_modified=summary.get('total_schemas', {}).get('modified', 0),
            impact_summary_html=impact_summary_html,
            risk_class=risk_class,
            risk_assessment=assessed['risk_assessment'],
            recommendations_html=rec_html,
            breaking_changes_html=breaking_html,
            non_breaking_changes_html=non_breaking_html,
            endpoints_html=endpoints_html
        )

    def _format_change_html(self, change, compatibility, include_details=True):
        severity = change.get("severity", "minor")

        location = ""
        if change.get("method") and change.get("path"):
            location = f"<code>{change['method']}</code> {change['path']}"
        elif change.get("schema"):
            location = f"模型: <code>{change['schema']}</code>"

        html = f'<div class="change-item severity-{severity}">'

        badges = []
        if severity == "critical":
            badges.append('<span class="badge badge-critical">严重</span>')
        elif severity == "major":
            badges.append('<span class="badge badge-major">重要</span>')
        elif severity == "minor":
            badges.append('<span class="badge badge-minor">次要</span>')
        else:
            badges.append('<span class="badge badge-info">提示</span>')

        if compatibility == "breaking":
            badges.append('<span class="badge badge-breaking">破坏性</span>')
        else:
            badges.append('<span class="badge badge-non-breaking">非破坏性</span>')

        html += f"<h3>{''.join(badges)} {change.get('description', '变更')}</h3>"

        if location:
            html += f"<p><strong>位置:</strong> {location}</p>"

        html += f"<p><strong>类型:</strong> {change.get('type', '')}</p>"
        html += f"<p><strong>影响:</strong> {change.get('impact', '')}</p>"

        if include_details:
            details = []
            if "old_value" in change and "new_value" in change:
                details.append(f"<li><strong>原值:</strong> <code>{change['old_value']}</code></li>")
                details.append(f"<li><strong>新值:</strong> <code>{change['new_value']}</code></li>")

            if "parameter_name" in change:
                details.append(f"<li><strong>参数:</strong> <code>{change.get('parameter_in', '')}.{change.get('parameter_name', '')}</code></li>")

            if "field_name" in change:
                details.append(f"<li><strong>字段:</strong> <code>{change.get('field_name', '')}</code></li>")

            if "composite_type" in change:
                ct = change.get("composite_type", "")
                if change.get("ref_name"):
                    details.append(f"<li><strong>复合结构:</strong> <code>{ct}</code> (引用模型: <code>{change.get('ref_name')}</code>)</li>")
                elif change.get("schema_id"):
                    details.append(f"<li><strong>复合结构:</strong> <code>{ct}</code> (模式: <code>{change.get('schema_id')}</code>)</li>")
                else:
                    details.append(f"<li><strong>复合结构:</strong> <code>{ct}</code></li>")

            if "field_path" in change:
                details.append(f"<li><strong>字段路径:</strong> <code>{change.get('field_path', '')}</code></li>")

            if "status_code" in change:
                details.append(f"<li><strong>状态码:</strong> <code>{change.get('status_code', '')}</code></li>")

            if change.get("added_values"):
                details.append(f"<li><strong>新增值:</strong> {change.get('added_values', [])}</li>")

            if change.get("removed_values"):
                details.append(f"<li><strong>移除值:</strong> {change.get('removed_values', [])}</li>")

            if details:
                html += '<div class="details"><strong>变更详情:</strong><ul>' + ''.join(details) + '</ul></div>'

        html += "</div>"
        return html

    def generate_json(self, diff_result):
        assessed = self.assessor.assess(diff_result)
        return {
            "generated_at": datetime.now().isoformat(),
            "diff_result": diff_result,
            "assessment": assessed
        }
