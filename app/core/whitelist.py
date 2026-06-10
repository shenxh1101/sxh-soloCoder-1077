import re
from fnmatch import fnmatch


class WhitelistManager:
    def __init__(self, rules=None):
        self.rules = rules or {
            "endpoints": [],
            "fields": [],
            "paths": []
        }

    def load_from_config(self, config):
        ignore_rules = config.get("ignore_rules", {})
        self.rules = {
            "endpoints": ignore_rules.get("endpoints", []),
            "fields": ignore_rules.get("fields", []),
            "paths": ignore_rules.get("paths", [])
        }

    def is_endpoint_ignored(self, endpoint_key):
        for pattern in self.rules.get("endpoints", []):
            if self._match_pattern(endpoint_key, pattern):
                return True
        return False

    def is_field_ignored(self, field_path):
        for pattern in self.rules.get("fields", []):
            if self._match_pattern(field_path, pattern):
                return True
        for pattern in self.rules.get("paths", []):
            if self._match_pattern(field_path, pattern):
                return True
        return False

    def _match_pattern(self, text, pattern):
        if "*" in pattern:
            return fnmatch(text, pattern)
        return text == pattern

    def filter_changes(self, changes):
        filtered = []
        for change in changes:
            if self._is_change_ignored(change):
                continue
            filtered.append(change)
        return filtered

    def _is_change_ignored(self, change):
        change_type = change.get("type", "")

        if change_type in ["endpoint_added", "endpoint_removed"]:
            endpoint_key = f"{change.get('method', '')} {change.get('path', '')}"
            return self.is_endpoint_ignored(endpoint_key)

        if change_type.startswith("endpoint") or change_type in [
            "parameter_added", "parameter_removed", "parameter_required_changed",
            "parameter_deprecated_changed", "request_body_added", "request_body_removed",
            "request_body_required_changed", "request_body_content_type_added",
            "request_body_content_type_removed", "response_status_added",
            "response_status_removed", "response_content_type_added",
            "response_content_type_removed"
        ]:
            endpoint_key = f"{change.get('method', '')} {change.get('path', '')}"
            if self.is_endpoint_ignored(endpoint_key):
                return True

        details = change.get("details", {})
        field_path = details.get("field_path") or change.get("field_path")
        if field_path and self.is_field_ignored(field_path):
            return True

        return False

    def add_endpoint_rule(self, pattern):
        if pattern not in self.rules["endpoints"]:
            self.rules["endpoints"].append(pattern)

    def add_field_rule(self, pattern):
        if pattern not in self.rules["fields"]:
            self.rules["fields"].append(pattern)

    def remove_endpoint_rule(self, pattern):
        if pattern in self.rules["endpoints"]:
            self.rules["endpoints"].remove(pattern)

    def remove_field_rule(self, pattern):
        if pattern in self.rules["fields"]:
            self.rules["fields"].remove(pattern)

    def get_rules(self):
        return self.rules.copy()
