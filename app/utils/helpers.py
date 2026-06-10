import os
import json
import hashlib
import yaml
import requests
from urllib.parse import urlparse


def load_spec_from_url(url, timeout=30):
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    content = response.text
    if url.endswith(".yaml") or url.endswith(".yml"):
        return yaml.safe_load(content)
    elif url.endswith(".json"):
        return json.loads(content)
    else:
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return yaml.safe_load(content)


def load_spec_from_file(path):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    if path.endswith(".yaml") or path.endswith(".yml"):
        return yaml.safe_load(content)
    elif path.endswith(".json"):
        return json.loads(content)
    else:
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return yaml.safe_load(content)


def load_spec(source):
    parsed = urlparse(source)
    if parsed.scheme in ("http", "https"):
        return load_spec_from_url(source)
    else:
        if not os.path.exists(source):
            raise FileNotFoundError(f"File not found: {source}")
        return load_spec_from_file(source)


def compute_hash(content):
    if isinstance(content, dict):
        content = json.dumps(content, sort_keys=True, ensure_ascii=False)
    elif isinstance(content, str):
        pass
    else:
        content = str(content)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def normalize_path(path):
    if not path.startswith("/"):
        path = "/" + path
    return path.rstrip("/")


def deep_merge(dict1, dict2):
    result = dict1.copy()
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def is_ignored(item, ignore_patterns):
    for pattern in ignore_patterns:
        if pattern.endswith("*"):
            prefix = pattern[:-1]
            if item.startswith(prefix):
                return True
        else:
            if item == pattern:
                return True
    return False
