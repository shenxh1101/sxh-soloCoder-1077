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
                change_entry = {
                    "type": detail["type"],
                    "path": change["path"],
                    "method": change["method"],
                    "severity": detail.get("severity", "minor"),
                    "breaking": detail.get("breaking", False),
                    "description": detail.get("description", ""),
                    "details": detail
                }
                for key in ["field_name", "field_path", "is_request_body", "required",
                           "parameter_name", "parameter_in", "composite_type",
                           "old_value", "new_value", "schema", "schema_id", "ref_name"]:
                    if key in detail:
                        change_entry[key] = detail[key]
                result["changes"].append(change_entry)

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
                change_entry = {
                    "type": detail["type"],
                    "schema": change["name"],
                    "severity": detail.get("severity", "minor"),
                    "breaking": detail.get("breaking", False),
                    "description": detail.get("description", ""),
                    "details": detail
                }
                for key in ["field_name", "field_path", "is_request_body", "required",
                           "parameter_name", "parameter_in", "composite_type",
                           "old_value", "new_value", "schema_id", "ref_name"]:
                    if key in detail:
                        change_entry[key] = detail[key]
                result["changes"].append(change_entry)

        result["changes"] = self.whitelist_manager.filter_changes(result["changes"])

        result["grouped_changes"] = self._generate_grouped_changes(result["changes"])

        result["impact_summary"] = self._generate_impact_summary(result["changes"])

        result["summary"] = self._generate_summary(result)
        return result

    def _generate_grouped_changes(self, changes):
        grouped = {
            "endpoints": {},
            "schemas": {}
        }

        for change in changes:
            if "path" in change and "method" in change:
                path = change["path"]
                method = change["method"]
                if path not in grouped["endpoints"]:
                    grouped["endpoints"][path] = {}
                if method not in grouped["endpoints"][path]:
                    grouped["endpoints"][path][method] = {
                        "parameters": [],
                        "request_body": [],
                        "responses": {},
                        "other": []
                    }

                entry = {k: v for k, v in change.items() if k != "details"}

                if "parameter_in" in change:
                    grouped["endpoints"][path][method]["parameters"].append(entry)
                elif change.get("is_request_body"):
                    grouped["endpoints"][path][method]["request_body"].append(entry)
                elif "status_code" in change or "response_code" in change or (not change.get("is_request_body", True) and "field_name" in change) or change.get("type", "").startswith("response"):
                    resp_code = str(change.get("status_code") or change.get("response_code", "default"))
                    if resp_code not in grouped["endpoints"][path][method]["responses"]:
                        grouped["endpoints"][path][method]["responses"][resp_code] = []
                    grouped["endpoints"][path][method]["responses"][resp_code].append(entry)
                else:
                    grouped["endpoints"][path][method]["other"].append(entry)

            elif "schema" in change and "path" not in change:
                schema_name = change["schema"]
                if schema_name not in grouped["schemas"]:
                    grouped["schemas"][schema_name] = []
                entry = {k: v for k, v in change.items() if k != "details"}
                grouped["schemas"][schema_name].append(entry)

        return grouped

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
                    if sc["type"] == "field_type_changed":
                        sc["type"] = "parameter_type_changed"
                        sc["description"] = f"参数{name}类型变更: {sc.get('old_value')} -> {sc.get('new_value')}"
                        sc["breaking"] = True
                        sc["severity"] = "major"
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
                        prefix=f"{body_path}.{content_type}",
                        is_request_body=True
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
                prefix=f"{body_path}.{ct}",
                is_request_body=True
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

    def _compare_field_schemas(self, schema_a, schema_b, prefix="", is_root_schema=False, is_request_body=False):
        changes = []
        context = {
            "is_request_body": is_request_body,
            "is_root_schema": is_root_schema
        }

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
            elif not is_root_schema:
                ref_name = schema_a["$ref"]
                schema_a_expanded = self.spec_a.get("schemas", {}).get(ref_name, {})
                schema_b_expanded = self.spec_b.get("schemas", {}).get(ref_name, {})
                if schema_a_expanded and schema_b_expanded:
                    sub_changes = self._compare_field_schemas(
                        schema_a_expanded,
                        schema_b_expanded,
                        prefix=f"{prefix}.{ref_name}" if prefix else ref_name,
                        is_root_schema=True,
                        is_request_body=is_request_body
                    )
                    changes.extend(sub_changes)
            return changes

        if schema_a.get("type") != schema_b.get("type"):
            field_path = f"{prefix}.type" if prefix else "type"
            if not self.whitelist_manager.is_field_ignored(field_path):
                field_name = prefix.split(".")[-1] if prefix else None
                changes.append({
                    "type": "field_type_changed",
                    "old_value": schema_a.get("type"),
                    "new_value": schema_b.get("type"),
                    "severity": "major",
                    "breaking": True,
                    "description": f"字段类型变更: {schema_a.get('type')} -> {schema_b.get('type')}",
                    "field_path": prefix,
                    "field_name": field_name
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
                prefix=f"{prefix}.items" if prefix else "items",
                is_request_body=is_request_body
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
                    is_breaking = is_required and (is_request_body or not is_root_schema)
                    change = {
                        "type": "field_added",
                        "field_name": prop,
                        "required": is_required,
                        "schema": props_b[prop],
                        "severity": "major" if is_required else "minor",
                        "breaking": is_breaking,
                        "description": f"{'新增必填' if is_required else '新增可选'}字段: {prop}",
                        "field_path": prefix,
                        "is_request_body": is_request_body
                    }
                    if is_breaking and is_required:
                        if is_request_body:
                            change["description"] += "（请求体新增必填字段，可能导致现有请求失败）"
                        else:
                            change["description"] += "（嵌套对象新增必填字段，可能导致解析失败）"
                    changes.append(change)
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
                    prefix=prop_path,
                    is_request_body=is_request_body
                )
                changes.extend(prop_changes)

                in_a = prop in required_a
                in_b = prop in required_b
                if in_a != in_b:
                    req_path = f"{prop_path}.required"
                    if not self.whitelist_manager.is_field_ignored(req_path):
                        is_breaking = not in_a and in_b and (is_request_body or not is_root_schema)
                        change = {
                            "type": "field_required_changed",
                            "field_name": prop,
                            "old_value": in_a,
                            "new_value": in_b,
                            "severity": "major",
                            "breaking": is_breaking,
                            "description": f"字段{prop}{'变为必填' if in_b else '变为可选'}",
                            "field_path": prefix,
                            "is_request_body": is_request_body
                        }
                        if is_breaking:
                            if is_request_body:
                                change["description"] += "（请求体字段变为必填，可能导致现有请求失败）"
                            else:
                                change["description"] += "（嵌套对象字段变为必填，可能导致解析失败）"
                        changes.append(change)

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

        oneOf_changes = self._compare_composite_schemas(
            schema_a.get("oneOf", []),
            schema_b.get("oneOf", []),
            prefix=f"{prefix}.oneOf" if prefix else "oneOf",
            composite_type="oneOf",
            is_request_body=is_request_body
        )
        changes.extend(oneOf_changes)

        anyOf_changes = self._compare_composite_schemas(
            schema_a.get("anyOf", []),
            schema_b.get("anyOf", []),
            prefix=f"{prefix}.anyOf" if prefix else "anyOf",
            composite_type="anyOf",
            is_request_body=is_request_body
        )
        changes.extend(anyOf_changes)

        allOf_changes = self._compare_composite_schemas(
            schema_a.get("allOf", []),
            schema_b.get("allOf", []),
            prefix=f"{prefix}.allOf" if prefix else "allOf",
            composite_type="allOf",
            is_request_body=is_request_body
        )
        changes.extend(allOf_changes)

        add_props_changes = self._compare_additional_properties(
            schema_a.get("additionalProperties"),
            schema_b.get("additionalProperties"),
            prefix=f"{prefix}.additionalProperties" if prefix else "additionalProperties",
            is_request_body=is_request_body
        )
        changes.extend(add_props_changes)

        return changes

    def _compare_composite_schemas(self, schemas_a, schemas_b, prefix, composite_type, is_request_body=False):
        changes = []

        def get_schema_identifier(schema):
            if "_ref_name" in schema:
                return schema["_ref_name"]
            if "$ref" in schema:
                return schema["$ref"]
            if "type" in schema:
                type_str = schema["type"]
                if "properties" in schema:
                    props = sorted(schema["properties"].keys())
                    return f"{type_str}:{','.join(props)}"
                return type_str
            return str(schema)

        def get_property_set(schema):
            if "properties" in schema:
                return set(schema["properties"].keys())
            return set()

        def get_required_set(schema):
            return set(schema.get("required", []))

        def get_property_type(schema, prop_name):
            if "properties" in schema and prop_name in schema["properties"]:
                return schema["properties"][prop_name].get("type")
            return None

        def schema_match_score(schema_a, schema_b):
            props_a = get_property_set(schema_a)
            props_b = get_property_set(schema_b)
            req_a = get_required_set(schema_a)
            req_b = get_required_set(schema_b)

            if not props_a and not props_b:
                return 1.0
            if not props_a or not props_b:
                return 0.0

            common_props = props_a & props_b
            if not common_props:
                return 0.0

            prop_overlap = len(common_props) / len(props_a | props_b)

            type_match_count = 0
            for prop in common_props:
                type_a = get_property_type(schema_a, prop)
                type_b = get_property_type(schema_b, prop)
                if type_a and type_b and type_a == type_b:
                    type_match_count += 1
            type_match_ratio = type_match_count / len(common_props) if common_props else 0.0

            if req_a or req_b:
                common_req = req_a & req_b
                req_union = req_a | req_b
                req_overlap = len(common_req) / len(req_union) if req_union else 0.0
            else:
                req_overlap = 1.0

            total_score = (prop_overlap * 0.5) + (type_match_ratio * 0.35) + (req_overlap * 0.15)

            return total_score

        def expand_schema_refs(schema, spec):
            if "$ref" in schema:
                ref_name = schema["$ref"]
                return spec.get("schemas", {}).get(ref_name, schema)
            return schema

        def get_stable_id(schema):
            if "_ref_name" in schema:
                return schema["_ref_name"]
            if "$ref" in schema:
                return schema["$ref"]
            if "type" in schema and "properties" in schema:
                props = sorted(schema["properties"].keys())
                if len(props) >= 2:
                    return f"{schema['type']}:{','.join(props[:2])}"
            return get_schema_identifier(schema)

        ids_a = [get_schema_identifier(s) for s in schemas_a]
        ids_b = [get_schema_identifier(s) for s in schemas_b]

        schemas_a_by_id = dict(zip(ids_a, schemas_a))
        schemas_b_by_id = dict(zip(ids_b, schemas_b))

        matched_a = set()
        matched_b = set()

        for sid_a in list(ids_a):
            if sid_a in ids_b:
                matched_a.add(sid_a)
                matched_b.add(sid_a)
                idx_a = ids_a.index(sid_a)
                idx_b = ids_b.index(sid_a)
                sub_changes = self._compare_field_schemas(
                    schemas_a[idx_a],
                    schemas_b[idx_b],
                    prefix=f"{prefix}[{idx_a}]",
                    is_request_body=is_request_body
                )
                for sc in sub_changes:
                    sc["composite_type"] = composite_type
                    sc["schema_id"] = sid_a
                    if composite_type == "allOf" and "_ref_name" in schemas_a[idx_a]:
                        sc["ref_name"] = schemas_a[idx_a]["_ref_name"]
                    if sc["type"] in ["field_added", "field_removed", "field_required_changed", "field_type_changed"]:
                        if composite_type == "allOf" and sc.get("ref_name"):
                            sc["description"] = f"{composite_type.upper()} 引用[{sc['ref_name']}] {sc['description']}"
                        else:
                            sc["description"] = f"{composite_type.upper()} 模式[{sid_a}] {sc['description']}"
                changes.extend(sub_changes)

        for sid_a in list(ids_a):
            if sid_a in matched_a:
                continue
            schema_a = schemas_a_by_id[sid_a]
            is_ref = "_ref_name" in schema_a or "$ref" in schema_a
            if is_ref:
                continue

            best_match = None
            best_score = 0.0
            second_best_score = 0.0
            for sid_b in list(ids_b):
                if sid_b in matched_b:
                    continue
                schema_b = schemas_b_by_id[sid_b]
                if "_ref_name" in schema_b or "$ref" in schema_b:
                    continue
                score = schema_match_score(schema_a, schema_b)
                if score > best_score:
                    second_best_score = best_score
                    best_score = score
                    best_match = sid_b
                elif score > second_best_score:
                    second_best_score = score

            score_gap = best_score - second_best_score
            if best_match and best_score >= 0.5 and score_gap >= 0.15:
                matched_a.add(sid_a)
                matched_b.add(best_match)
                stable_id = get_stable_id(schema_a)
                idx_a = ids_a.index(sid_a)
                idx_b = ids_b.index(best_match)
                sub_changes = self._compare_field_schemas(
                    schema_a,
                    schemas_b_by_id[best_match],
                    prefix=f"{prefix}[{idx_a}]",
                    is_request_body=is_request_body
                )
                for sc in sub_changes:
                    sc["composite_type"] = composite_type
                    sc["schema_id"] = stable_id
                    if sc["type"] in ["field_added", "field_removed", "field_required_changed", "field_type_changed"]:
                        sc["description"] = f"{composite_type.upper()} 模式[{stable_id}] {sc['description']}"
                changes.extend(sub_changes)

        for sid_a in list(ids_a):
            if sid_a in matched_a:
                continue
            field_path = f"{prefix}.removed.{sid_a}"
            if not self.whitelist_manager.is_field_ignored(field_path):
                removed_schema = schemas_a_by_id[sid_a]
                changes.append({
                    "type": f"{composite_type}_option_removed",
                    "composite_type": composite_type,
                    "schema_id": sid_a,
                    "schema": removed_schema,
                    "severity": "major",
                    "breaking": True,
                    "description": f"{composite_type.upper()} 移除模式: {sid_a}（可能导致现有请求失败）",
                    "field_path": prefix
                })
                expanded = expand_schema_refs(removed_schema, self.spec_a)
                if "properties" in expanded:
                    for prop_name, prop_schema in expanded["properties"].items():
                        prop_path = f"{prefix}.removed.{sid_a}.{prop_name}"
                        if not self.whitelist_manager.is_field_ignored(prop_path):
                            changes.append({
                                "type": "field_removed",
                                "field_name": prop_name,
                                "composite_type": composite_type,
                                "schema_id": sid_a,
                                "severity": "major",
                                "breaking": True,
                                "description": f"{composite_type.upper()} 模式[{sid_a}]删除字段: {prop_name}",
                                "field_path": f"{prefix}.{sid_a}"
                            })

        for sid_b in list(ids_b):
            if sid_b in matched_b:
                continue
            field_path = f"{prefix}.added.{sid_b}"
            if not self.whitelist_manager.is_field_ignored(field_path):
                added_schema = schemas_b_by_id[sid_b]
                changes.append({
                    "type": f"{composite_type}_option_added",
                    "composite_type": composite_type,
                    "schema_id": sid_b,
                    "schema": added_schema,
                    "severity": "minor",
                    "breaking": False,
                    "description": f"{composite_type.upper()} 新增可选模式: {sid_b}",
                    "field_path": prefix
                })
                expanded = expand_schema_refs(added_schema, self.spec_b)
                if "properties" in expanded:
                    for prop_name, prop_schema in expanded["properties"].items():
                        is_required = prop_name in expanded.get("required", [])
                        prop_path = f"{prefix}.added.{sid_b}.{prop_name}"
                        if not self.whitelist_manager.is_field_ignored(prop_path):
                            changes.append({
                                "type": "field_added",
                                "field_name": prop_name,
                                "required": is_required,
                                "schema": prop_schema,
                                "composite_type": composite_type,
                                "schema_id": sid_b,
                                "severity": "minor",
                                "breaking": False,
                                "description": f"{composite_type.upper()} 模式[{sid_b}]新增{'必填' if is_required else '可选'}字段: {prop_name}",
                                "field_path": f"{prefix}.{sid_b}"
                            })

        return changes

    def _compare_additional_properties(self, ap_a, ap_b, prefix, is_request_body=False):
        changes = []

        if ap_a is None and ap_b is None:
            return changes

        if ap_a is None and ap_b is not None:
            if not self.whitelist_manager.is_field_ignored(prefix):
                changes.append({
                    "type": "additional_properties_added",
                    "schema": ap_b,
                    "severity": "minor",
                    "breaking": False,
                    "description": "新增 additionalProperties 约束",
                    "field_path": prefix
                })
            return changes

        if ap_a is not None and ap_b is None:
            if not self.whitelist_manager.is_field_ignored(prefix):
                changes.append({
                    "type": "additional_properties_removed",
                    "severity": "major",
                    "breaking": is_request_body,
                    "description": "移除 additionalProperties 约束（可能导致请求/响应解析变化）",
                    "field_path": prefix
                })
            return changes

        if ap_a != ap_b:
            if not self.whitelist_manager.is_field_ignored(prefix):
                if isinstance(ap_a, dict) and isinstance(ap_b, dict):
                    schema_changes = self._compare_field_schemas(
                        ap_a, ap_b, prefix=prefix, is_request_body=is_request_body
                    )
                    for sc in schema_changes:
                        sc["field_path"] = prefix
                        sc["description"] = f"additionalProperties {sc['description']}"
                        sc["type"] = f"additional_properties_{sc['type'].replace('field_', '')}"
                        sc["composite_type"] = "additionalProperties"
                    changes.extend(schema_changes)
                else:
                    changes.append({
                        "type": "additional_properties_changed",
                        "old_value": ap_a,
                        "new_value": ap_b,
                        "severity": "major",
                        "breaking": is_request_body,
                        "description": f"additionalProperties 约束变更: {ap_a} -> {ap_b}",
                        "field_path": prefix,
                        "composite_type": "additionalProperties"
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

    def _generate_impact_summary(self, changes):
        impact = {
            "by_endpoint": {},
            "by_schema": {}
        }

        for change in changes:
            if not change.get("breaking"):
                continue

            is_request = change.get("is_request_body", False)
            is_parameter = "parameter_in" in change

            if "path" in change and "method" in change:
                path = change["path"]
                method = change["method"]
                key = f"{method} {path}"
                if key not in impact["by_endpoint"]:
                    impact["by_endpoint"][key] = {
                        "path": path,
                        "method": method,
                        "parameter_breaking_fields": 0,
                        "request_breaking_fields": 0,
                        "response_breaking_fields": 0,
                        "total_breaking_fields": 0,
                        "fields": []
                    }

                if is_parameter:
                    location = "parameter"
                elif is_request:
                    location = "request"
                else:
                    location = "response"

                field_info = {
                    "field_name": change.get("field_name", change.get("parameter_name", change.get("type"))),
                    "type": change.get("type"),
                    "location": location,
                    "parameter_in": change.get("parameter_in"),
                    "severity": change.get("severity"),
                    "description": change.get("description")
                }

                if is_parameter:
                    impact["by_endpoint"][key]["parameter_breaking_fields"] += 1
                elif is_request:
                    impact["by_endpoint"][key]["request_breaking_fields"] += 1
                else:
                    impact["by_endpoint"][key]["response_breaking_fields"] += 1
                impact["by_endpoint"][key]["total_breaking_fields"] += 1
                impact["by_endpoint"][key]["fields"].append(field_info)

            elif "schema" in change and "path" not in change:
                schema_name = change["schema"]
                if schema_name not in impact["by_schema"]:
                    impact["by_schema"][schema_name] = {
                        "schema_name": schema_name,
                        "breaking_fields": 0,
                        "fields": []
                    }

                field_info = {
                    "field_name": change.get("field_name", change.get("type")),
                    "type": change.get("type"),
                    "severity": change.get("severity"),
                    "description": change.get("description")
                }

                impact["by_schema"][schema_name]["breaking_fields"] += 1
                impact["by_schema"][schema_name]["fields"].append(field_info)

        impact["by_endpoint"] = dict(sorted(
            impact["by_endpoint"].items(),
            key=lambda x: x[1]["total_breaking_fields"],
            reverse=True
        ))
        impact["by_schema"] = dict(sorted(
            impact["by_schema"].items(),
            key=lambda x: x[1]["breaking_fields"],
            reverse=True
        ))

        return impact
