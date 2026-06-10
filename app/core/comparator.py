from app.core.parser import OpenAPIParser
from app.core.whitelist import WhitelistManager


class APIComparator:
    def __init__(self, spec_a, spec_b, whitelist_manager=None):
        self.parser_a = OpenAPIParser(spec_a)
        self.parser_b = OpenAPIParser(spec_b)
        self.spec_a = self.parser_a.get_normalized_spec()
        self.spec_b = self.parser_b.get_normalized_spec()
        self.whitelist_manager = whitelist_manager or WhitelistManager()

    def compare(self):
        result = {
            "info": {
                "title_a": self.spec_a.get("info", {}).get("title", ""),
                "version_a": self.spec_a.get("info", {}).get("version", ""),
                "title_b": self.spec_b.get("info", {}).get("title", ""),
                "version_b": self.spec_b.get("info", {}).get("version", ""),
            },
            "endpoints": {
                "added": [],
                "removed": [],
                "modified": []
            },
            "schemas": {
                "added": [],
                "removed": [],
                "modified": []
            },
            "changes": []
        }

        result["endpoints"] = self._compare_endpoints()
        result["schemas"] = self._compare_toplevel_schemas()

        for change in result["endpoints"]["added"]:
            result["changes"].append({
                "type": "endpoint_added",
                "path": change["path"],
                "method": change["method"],
                "severity": "minor",
                "breaking": False,
                "description": f"新增接口: {change['method']} {change['path']}",
                "details": change
            })

        for change in result["endpoints"]["removed"]:
            result["changes"].append({
                "type": "endpoint_removed",
                "path": change["path"],
                "method": change["method"],
                "severity": "critical",
                "breaking": True,
                "description": f"删除接口: {change['method']} {change['path']}",
                "details": change
            })

        for change in result["endpoints"]["modified"]:
            for detail in change["changes"]:
                result["changes"].append({
                    "type": detail["type"],
                    "path": change["path"],
                    "method": change["method"],
                    "severity": detail.get("severity", "minor"),
                    "breaking": detail.get("breaking", False),
                    "description": detail.get("description", ""),
                    "details": detail
                })

        for change in result["schemas"]["added"]:
            result["changes"].append({
                "type": "schema_added",
                "schema": change["name"],
                "severity": "minor",
                "breaking": False,
                "description": f"新增数据模型: {change['name']}",
                "details": change
            })

        for change in result["schemas"]["removed"]:
            result["changes"].append({
                "type": "schema_removed",
                "schema": change["name"],
                "severity": "major",
                "breaking": True,
                "description": f"删除数据模型: {change['name']}",
                "details": change
            })

        for change in result["schemas"]["modified"]:
            for detail in change["changes"]:
                result["changes"].append({
                    "type": detail["type"],
                    "schema": change["name"],
                    "severity": detail.get("severity", "minor"),
                    "breaking": detail.get("breaking", False),
                    "description": detail.get("description", ""),
                    "details": detail
                })

        result["changes"] = self.whitelist_manager.filter_changes(result["changes"])

        result["summary"] = self._generate_summary(result)
        return result

    def _compare_endpoints(self):
        paths_a = self.spec_a["paths"]
        paths_b = self.spec_b["paths"]

        added = []
        removed = []
        modified = []

        all_paths = set(paths_a.keys()) | set(paths_b.keys())

        for path in all_paths:
            methods_a = set(paths_a.get(path, {}).keys())
            methods_b = set(paths_b.get(path, {}).keys())

            for method in methods_b - methods_a:
                endpoint_key = f"{method.upper()} {path}"
                if not self.whitelist_manager.is_endpoint_ignored(endpoint_key):
                    added.append({
                        "path": path,
                        "method": method.upper(),
                        "operation": paths_b[path][method]
                    })

            for method in methods_a - methods_b:
                endpoint_key = f"{method.upper()} {path}"
                if not self.whitelist_manager.is_endpoint_ignored(endpoint_key):
                    removed.append({
                        "path": path,
                        "method": method.upper(),
                        "operation": paths_a[path][method]
                    })

            for method in methods_a & methods_b:
                endpoint_key = f"{method.upper()} {path}"
                if self.whitelist_manager.is_endpoint_ignored(endpoint_key):
                    continue
                op_a = paths_a[path][method]
                op_b = paths_b[path][method]
                changes = self._compare_operations(op_a, op_b, path, method)
                if changes:
                    modified.append({
                        "path": path,
                        "method": method.upper(),
                        "changes": changes
                    })

        return {"added": added, "removed": removed, "modified": modified}

    def _compare_operations(self, op_a, op_b, path, method):
        changes = []

        if op_a.get("deprecated") != op_b.get("deprecated"):
            changes.append({
                "type": "deprecation_changed",
                "field": "deprecated",
                "old_value": op_a.get("deprecated", False),
                "new_value": op_b.get("deprecated", False),
                "severity": "minor" if op_b.get("deprecated") else "info",
                "breaking": op_a.get("deprecated") and not op_b.get("deprecated"),
                "description": f"接口{'标记为' if op_b.get('deprecated') else '取消'}弃用: {method.upper()} {path}"
            })

        param_changes = self._compare_parameters(
            op_a.get("parameters", []),
            op_b.get("parameters", []),
            path,
            method
        )
        changes.extend(param_changes)

        request_body_changes = self._compare_request_body(
            op_a.get("requestBody"),
            op_b.get("requestBody"),
            path,
            method
        )
        changes.extend(request_body_changes)

        response_changes = self._compare_responses(
            op_a.get("responses", {}),
            op_b.get("responses", {}),
            path,
            method
        )
        changes.extend(response_changes)

        return changes

    def _compare_parameters(self, params_a, params_b, path, method):
        changes = []

        params_a_dict = {(p["name"], p["in"]): p for p in params_a}
        params_b_dict = {(p["name"], p["in"]): p for p in params_b}

        all_keys = set(params_a_dict.keys()) | set(params_b_dict.keys())

        for key in all_keys:
            name, param_in = key
            field_path = f"{method.upper()} {path}.{param_in}.{name}"

            if key not in params_a_dict:
                if not self.whitelist_manager.is_field_ignored(field_path):
                    p = params_b_dict[key]
                    changes.append({
                        "type": "parameter_added",
                        "parameter_name": name,
                        "parameter_in": param_in,
                        "required": p.get("required", False),
                        "schema": p.get("schema", {}),
                        "severity": "major" if p.get("required") else "minor",
                        "breaking": p.get("required", False),
                        "description": f"新增{'必填' if p.get('required') else '可选'}{param_in}参数: {name}"
                    })
            elif key not in params_b_dict:
                if not self.whitelist_manager.is_field_ignored(field_path):
                    changes.append({
                        "type": "parameter_removed",
                        "parameter_name": name,
                        "parameter_in": param_in,
                        "severity": "major",
                        "breaking": True,
                        "description": f"删除{param_in}参数: {name}"
                    })
            else:
                p_a = params_a_dict[key]
                p_b = params_b_dict[key]

                if p_a.get("required") != p_b.get("required"):
                    if not self.whitelist_manager.is_field_ignored(field_path + ".required"):
                        changes.append({
                            "type": "parameter_required_changed",
                            "parameter_name": name,
                            "parameter_in": param_in,
                            "old_value": p_a.get("required", False),
                            "new_value": p_b.get("required", False),
                            "severity": "major",
                            "breaking": not p_a.get("required") and p_b.get("required"),
                            "description": f"参数{name}{'变为必填' if p_b.get('required') else '变为可选'}"
                        })

                if p_a.get("deprecated") != p_b.get("deprecated"):
                    changes.append({
                        "type": "parameter_deprecated_changed",
                        "parameter_name": name,
                        "parameter_in": param_in,
                        "old_value": p_a.get("deprecated", False),
                        "new_value": p_b.get("deprecated", False),
                        "severity": "minor",
                        "breaking": False,
                        "description": f"参数{name}{'标记为' if p_b.get('deprecated') else '取消'}弃用"
                    })

                schema_changes = self._compare_field_schemas(
                    p_a.get("schema", {}),
                    p_b.get("schema", {}),
                    prefix=field_path
                )
                for sc in schema_changes:
                    sc["parameter_name"] = name
                    sc["parameter_in"] = param_in
                changes.extend(schema_changes)

        return changes

    def _compare_request_body(self, body_a, body_b, path, method):
        changes = []

        if body_a is None and body_b is None:
            return changes

        body_path = f"{method.upper()} {path}.requestBody"

        if body_a is None and body_b is not None:
            if not self.whitelist_manager.is_field_ignored(body_path):
                changes.append({
                    "type": "request_body_added",
                    "required": body_b.get("required", False),
                    "severity": "major" if body_b.get("required") else "minor",
                    "breaking": body_b.get("required", False),
                    "description": "新增请求体"
                })
                for content_type, content in body_b.get("content", {}).items():
                    schema_changes = self._compare_field_schemas(
                        {},
                        content.get("schema", {}),
                        prefix=f"{body_path}.{content_type}"
                    )
                    changes.extend(schema_changes)
            return changes

        if body_a is not None and body_b is None:
            if not self.whitelist_manager.is_field_ignored(body_path):
                changes.append({
                    "type": "request_body_removed",
                    "severity": "major",
                    "breaking": True,
                    "description": "删除请求体"
                })
            return changes

        if body_a.get("required") != body_b.get("required"):
            if not self.whitelist_manager.is_field_ignored(body_path + ".required"):
                changes.append({
                    "type": "request_body_required_changed",
                    "old_value": body_a.get("required", False),
                    "new_value": body_b.get("required", False),
                    "severity": "major",
                    "breaking": not body_a.get("required") and body_b.get("required"),
                    "description": f"请求体{'变为必填' if body_b.get('required') else '变为可选'}"
                })

        content_types_a = set(body_a.get("content", {}).keys())
        content_types_b = set(body_b.get("content", {}).keys())

        for ct in content_types_b - content_types_a:
            if not self.whitelist_manager.is_field_ignored(f"{body_path}.{ct}"):
                changes.append({
                    "type": "request_body_content_type_added",
                    "content_type": ct,
                    "severity": "minor",
                    "breaking": False,
                    "description": f"新增请求体Content-Type: {ct}"
                })

        for ct in content_types_a - content_types_b:
            if not self.whitelist_manager.is_field_ignored(f"{body_path}.{ct}"):
                changes.append({
                    "type": "request_body_content_type_removed",
                    "content_type": ct,
                    "severity": "major",
                    "breaking": True,
                    "description": f"删除请求体Content-Type: {ct}"
                })

        for ct in content_types_a & content_types_b:
            schema_a = body_a["content"][ct].get("schema", {})
            schema_b = body_b["content"][ct].get("schema", {})
            schema_changes = self._compare_field_schemas(
                schema_a,
                schema_b,
                prefix=f"{body_path}.{ct}"
            )
            changes.extend(schema_changes)

        return changes

    def _compare_responses(self, responses_a, responses_b, path, method):
        changes = []

        status_codes_a = set(responses_a.keys())
        status_codes_b = set(responses_b.keys())

        for sc in status_codes_b - status_codes_a:
            resp_path = f"{method.upper()} {path}.response.{sc}"
            if not self.whitelist_manager.is_field_ignored(resp_path):
                changes.append({
                    "type": "response_status_added",
                    "status_code": sc,
                    "severity": "minor",
                    "breaking": False,
                    "description": f"新增响应状态码: {sc}"
                })

        for sc in status_codes_a - status_codes_b:
            resp_path = f"{method.upper()} {path}.response.{sc}"
            if not self.whitelist_manager.is_field_ignored(resp_path):
                changes.append({
                    "type": "response_status_removed",
                    "status_code": sc,
                    "severity": "major" if sc.startswith("2") else "minor",
                    "breaking": sc.startswith("2"),
                    "description": f"删除响应状态码: {sc}"
                })

        for sc in status_codes_a & status_codes_b:
            resp_a = responses_a[sc]
            resp_b = responses_b[sc]
            resp_path = f"{method.upper()} {path}.response.{sc}"

            content_types_a = set(resp_a.get("content", {}).keys())
            content_types_b = set(resp_b.get("content", {}).keys())

            for ct in content_types_b - content_types_a:
                if not self.whitelist_manager.is_field_ignored(f"{resp_path}.{ct}"):
                    changes.append({
                        "type": "response_content_type_added",
                        "status_code": sc,
                        "content_type": ct,
                        "severity": "minor",
                        "breaking": False,
                        "description": f"响应{sc}新增Content-Type: {ct}"
                    })

            for ct in content_types_a - content_types_b:
                if not self.whitelist_manager.is_field_ignored(f"{resp_path}.{ct}"):
                    changes.append({
                        "type": "response_content_type_removed",
                        "status_code": sc,
                        "content_type": ct,
                        "severity": "major",
                        "breaking": True,
                        "description": f"响应{sc}删除Content-Type: {ct}"
                    })

            for ct in content_types_a & content_types_b:
                schema_a = resp_a["content"][ct].get("schema", {})
                schema_b = resp_b["content"][ct].get("schema", {})
                schema_changes = self._compare_field_schemas(
                    schema_a,
                    schema_b,
                    prefix=f"{resp_path}.{ct}"
                )
                for sc_change in schema_changes:
                    sc_change["status_code"] = sc
                    sc_change["content_type"] = ct
                changes.extend(schema_changes)

        return changes

    def _compare_toplevel_schemas(self):
        schemas_a = self.spec_a.get("schemas", {})
        schemas_b = self.spec_b.get("schemas", {})

        added = []
        removed = []
        modified = []

        all_names = set(schemas_a.keys()) | set(schemas_b.keys())

        for name in all_names:
            schema_path = f"schema.{name}"

            if name not in schemas_a:
                if not self.whitelist_manager.is_field_ignored(schema_path):
                    added.append({
                        "name": name,
                        "schema": schemas_b[name]
                    })
            elif name not in schemas_b:
                if not self.whitelist_manager.is_field_ignored(schema_path):
                    removed.append({
                        "name": name,
                        "schema": schemas_a[name]
                    })
            else:
                schema_changes = self._compare_field_schemas(
                    schemas_a[name],
                    schemas_b[name],
                    prefix=schema_path,
                    is_root_schema=True
                )
                if schema_changes:
                    modified.append({
                        "name": name,
                        "changes": schema_changes
                    })

        return {"added": added, "removed": removed, "modified": modified}

    def _compare_field_schemas(self, schema_a, schema_b, prefix="", is_root_schema=False):
        changes = []

        if "$ref" in schema_a and "$ref" in schema_b:
            if schema_a["$ref"] != schema_b["$ref"]:
                field_path = f"{prefix}.$ref" if prefix else "$ref"
                if not self.whitelist_manager.is_field_ignored(field_path):
                    changes.append({
                        "type": "schema_ref_changed",
                        "old_value": schema_a["$ref"],
                        "new_value": schema_b["$ref"],
                        "severity": "major",
                        "breaking": True,
                        "description": f"引用模型变更: {schema_a['$ref']} -> {schema_b['$ref']}",
                        "field_path": prefix
                    })
            return changes

        if schema_a.get("type") != schema_b.get("type"):
            field_path = f"{prefix}.type" if prefix else "type"
            if not self.whitelist_manager.is_field_ignored(field_path):
                changes.append({
                    "type": "field_type_changed",
                    "old_value": schema_a.get("type"),
                    "new_value": schema_b.get("type"),
                    "severity": "major",
                    "breaking": True,
                    "description": f"字段类型变更: {schema_a.get('type')} -> {schema_b.get('type')}",
                    "field_path": prefix
                })

        if schema_a.get("format") != schema_b.get("format"):
            field_path = f"{prefix}.format" if prefix else "format"
            if not self.whitelist_manager.is_field_ignored(field_path):
                changes.append({
                    "type": "field_format_changed",
                    "old_value": schema_a.get("format"),
                    "new_value": schema_b.get("format"),
                    "severity": "minor",
                    "breaking": False,
                    "description": f"字段格式变更: {schema_a.get('format')} -> {schema_b.get('format')}",
                    "field_path": prefix
                })

        if "items" in schema_a and "items" in schema_b:
            item_changes = self._compare_field_schemas(
                schema_a["items"],
                schema_b["items"],
                prefix=f"{prefix}.items" if prefix else "items"
            )
            changes.extend(item_changes)

        props_a = schema_a.get("properties", {})
        props_b = schema_b.get("properties", {})
        required_a = set(schema_a.get("required", []))
        required_b = set(schema_b.get("required", []))

        all_props = set(props_a.keys()) | set(props_b.keys())

        for prop in all_props:
            prop_path = f"{prefix}.{prop}" if prefix else prop

            if prop not in props_a:
                if not self.whitelist_manager.is_field_ignored(prop_path):
                    is_required = prop in required_b
                    changes.append({
                        "type": "field_added",
                        "field_name": prop,
                        "required": is_required,
                        "schema": props_b[prop],
                        "severity": "major" if is_required else "minor",
                        "breaking": is_required and not is_root_schema,
                        "description": f"{'新增必填' if is_required else '新增可选'}字段: {prop}",
                        "field_path": prefix
                    })
            elif prop not in props_b:
                if not self.whitelist_manager.is_field_ignored(prop_path):
                    changes.append({
                        "type": "field_removed",
                        "field_name": prop,
                        "severity": "major",
                        "breaking": True,
                        "description": f"删除字段: {prop}",
                        "field_path": prefix
                    })
            else:
                prop_changes = self._compare_field_schemas(
                    props_a[prop],
                    props_b[prop],
                    prefix=prop_path
                )
                changes.extend(prop_changes)

                in_a = prop in required_a
                in_b = prop in required_b
                if in_a != in_b:
                    req_path = f"{prop_path}.required"
                    if not self.whitelist_manager.is_field_ignored(req_path):
                        changes.append({
                            "type": "field_required_changed",
                            "field_name": prop,
                            "old_value": in_a,
                            "new_value": in_b,
                            "severity": "major",
                            "breaking": not in_a and in_b,
                            "description": f"字段{prop}{'变为必填' if in_b else '变为可选'}",
                            "field_path": prefix
                        })

        enum_a = schema_a.get("enum")
        enum_b = schema_b.get("enum")
        if enum_a != enum_b:
            enum_path = f"{prefix}.enum" if prefix else "enum"
            if not self.whitelist_manager.is_field_ignored(enum_path):
                removed = set(enum_a or []) - set(enum_b or [])
                added = set(enum_b or []) - set(enum_a or [])
                changes.append({
                    "type": "enum_changed",
                    "old_value": enum_a,
                    "new_value": enum_b,
                    "added_values": list(added),
                    "removed_values": list(removed),
                    "severity": "major" if removed else "minor",
                    "breaking": len(removed) > 0,
                    "description": f"枚举值变更，移除: {list(removed)}, 新增: {list(added)}",
                    "field_path": prefix
                })

        return changes

    def _generate_summary(self, result):
        breaking_changes = [c for c in result["changes"] if c.get("breaking")]
        non_breaking_changes = [c for c in result["changes"] if not c.get("breaking")]

        return {
            "total_endpoints": {
                "old": len(self.spec_a["paths"]),
                "new": len(self.spec_b["paths"]),
                "added": len(result["endpoints"]["added"]),
                "removed": len(result["endpoints"]["removed"]),
                "modified": len(result["endpoints"]["modified"])
            },
            "total_schemas": {
                "old": len(self.spec_a["schemas"]),
                "new": len(self.spec_b["schemas"]),
                "added": len(result["schemas"]["added"]),
                "removed": len(result["schemas"]["removed"]),
                "modified": len(result["schemas"]["modified"])
            },
            "total_changes": len(result["changes"]),
            "breaking_changes": len(breaking_changes),
            "non_breaking_changes": len(non_breaking_changes),
            "has_breaking_changes": len(breaking_changes) > 0
        }
