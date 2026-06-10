import json
import re
from app.utils.helpers import normalize_path, load_spec


class OpenAPIParser:
    def __init__(self, spec):
        if isinstance(spec, str):
            self.spec = load_spec(spec)
        else:
            self.spec = spec
        self.version = self._detect_version()
        self.normalized_spec = self._normalize()

    def _detect_version(self):
        if "openapi" in self.spec:
            version = self.spec["openapi"]
            if version.startswith("3."):
                return "openapi3"
        elif "swagger" in self.spec:
            version = self.spec["swagger"]
            if version.startswith("2."):
                return "swagger2"
        raise ValueError(f"Unsupported API specification version: {self.spec}")

    def _normalize(self):
        if self.version == "openapi3":
            return self._normalize_openapi3()
        elif self.version == "swagger2":
            return self._normalize_swagger2()

    def _normalize_openapi3(self):
        result = {
            "info": self.spec.get("info", {}),
            "servers": self.spec.get("servers", []),
            "paths": {},
            "schemas": self.spec.get("components", {}).get("schemas", {}),
            "security": self.spec.get("security", [])
        }

        paths = self.spec.get("paths", {})
        for raw_path, path_item in paths.items():
            normalized_path = normalize_path(raw_path)
            result["paths"][normalized_path] = self._parse_path_item(path_item)

        return result

    def _normalize_swagger2(self):
        result = {
            "info": self.spec.get("info", {}),
            "host": self.spec.get("host", ""),
            "basePath": self.spec.get("basePath", "/"),
            "schemes": self.spec.get("schemes", []),
            "paths": {},
            "schemas": self.spec.get("definitions", {}),
            "security": self.spec.get("security", [])
        }

        paths = self.spec.get("paths", {})
        for raw_path, path_item in paths.items():
            normalized_path = normalize_path(raw_path)
            result["paths"][normalized_path] = self._parse_path_item(path_item, is_swagger2=True)

        return result

    def _parse_path_item(self, path_item, is_swagger2=False):
        result = {}
        http_methods = {"get", "post", "put", "delete", "patch", "head", "options", "trace"}

        for key, value in path_item.items():
            if key.lower() in http_methods:
                method = key.lower()
                result[method] = self._parse_operation(value, is_swagger2)
            elif key == "parameters":
                pass

        return result

    def _parse_operation(self, operation, is_swagger2=False):
        result = {
            "summary": operation.get("summary", ""),
            "description": operation.get("description", ""),
            "operationId": operation.get("operationId", ""),
            "tags": operation.get("tags", []),
            "parameters": self._parse_parameters(operation.get("parameters", []), is_swagger2),
            "requestBody": self._parse_request_body(operation, is_swagger2),
            "responses": self._parse_responses(operation.get("responses", {}), is_swagger2),
            "deprecated": operation.get("deprecated", False),
            "security": operation.get("security", [])
        }
        return result

    def _parse_parameters(self, parameters, is_swagger2=False):
        result = []
        for param in parameters:
            if "$ref" in param:
                param = self._resolve_ref(param["$ref"])

            parsed = {
                "name": param.get("name", ""),
                "in": param.get("in", ""),
                "description": param.get("description", ""),
                "required": param.get("required", False),
                "deprecated": param.get("deprecated", False),
                "schema": self._parse_schema(param.get("schema", {}) if not is_swagger2 else param)
            }
            result.append(parsed)
        return result

    def _parse_request_body(self, operation, is_swagger2=False):
        if is_swagger2:
            body_params = [
                p for p in operation.get("parameters", [])
                if p.get("in") == "body"
            ]
            if not body_params:
                form_params = [
                    p for p in operation.get("parameters", [])
                    if p.get("in") == "formData"
                ]
                if not form_params:
                    return None
                return {
                    "description": "",
                    "required": any(p.get("required", False) for p in form_params),
                    "content": {
                        "application/x-www-form-urlencoded": {
                            "schema": self._parse_form_schema(form_params)
                        }
                    }
                }
            body_param = body_params[0]
            return {
                "description": body_param.get("description", ""),
                "required": body_param.get("required", False),
                "content": {
                    "application/json": {
                        "schema": self._parse_schema(body_param.get("schema", {}))
                    }
                }
            }

        request_body = operation.get("requestBody")
        if not request_body:
            return None

        if "$ref" in request_body:
            request_body = self._resolve_ref(request_body["$ref"])

        result = {
            "description": request_body.get("description", ""),
            "required": request_body.get("required", False),
            "content": {}
        }

        for content_type, content in request_body.get("content", {}).items():
            result["content"][content_type] = {
                "schema": self._parse_schema(content.get("schema", {}))
            }

        return result

    def _parse_form_schema(self, form_params):
        properties = {}
        required = []
        for param in form_params:
            if "$ref" in param:
                param = self._resolve_ref(param["$ref"])
            properties[param["name"]] = self._parse_schema(param)
            if param.get("required", False):
                required.append(param["name"])
        return {
            "type": "object",
            "properties": properties,
            "required": required
        }

    def _parse_responses(self, responses, is_swagger2=False):
        result = {}
        for status_code, response in responses.items():
            if "$ref" in response:
                response = self._resolve_ref(response["$ref"])

            parsed_response = {
                "description": response.get("description", ""),
                "content": {}
            }

            if is_swagger2:
                schema = response.get("schema")
                if schema:
                    parsed_response["content"]["application/json"] = {
                        "schema": self._parse_schema(schema)
                    }
            else:
                for content_type, content in response.get("content", {}).items():
                    parsed_response["content"][content_type] = {
                        "schema": self._parse_schema(content.get("schema", {}))
                    }

            result[status_code] = parsed_response
        return result

    def _parse_schema(self, schema):
        if not schema:
            return {}

        if "$ref" in schema:
            ref_name = schema["$ref"].split("/")[-1]
            return {"$ref": ref_name}

        result = {}

        if "type" in schema:
            result["type"] = schema["type"]

        if "format" in schema:
            result["format"] = schema["format"]

        if "items" in schema:
            result["items"] = self._parse_schema(schema["items"])

        if "properties" in schema:
            result["properties"] = {}
            for prop_name, prop_schema in schema["properties"].items():
                result["properties"][prop_name] = self._parse_schema(prop_schema)

        if "required" in schema:
            result["required"] = schema["required"]

        if "enum" in schema:
            result["enum"] = schema["enum"]

        if "allOf" in schema:
            result["allOf"] = [self._parse_schema(s) for s in schema["allOf"]]

        if "oneOf" in schema:
            result["oneOf"] = [self._parse_schema(s) for s in schema["oneOf"]]

        if "anyOf" in schema:
            result["anyOf"] = [self._parse_schema(s) for s in schema["anyOf"]]

        if "additionalProperties" in schema:
            if isinstance(schema["additionalProperties"], dict):
                result["additionalProperties"] = self._parse_schema(schema["additionalProperties"])
            else:
                result["additionalProperties"] = schema["additionalProperties"]

        return result

    def _resolve_ref(self, ref):
        parts = ref.replace("#/", "").split("/")
        current = self.spec
        for part in parts:
            if part in current:
                current = current[part]
            else:
                raise ValueError(f"Could not resolve reference: {ref}")
        return current

    def get_endpoints(self):
        endpoints = []
        for path, methods in self.normalized_spec["paths"].items():
            for method, operation in methods.items():
                endpoints.append({
                    "path": path,
                    "method": method.upper(),
                    "operationId": operation.get("operationId", ""),
                    "summary": operation.get("summary", "")
                })
        return endpoints

    def get_normalized_spec(self):
        return self.normalized_spec
