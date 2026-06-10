import requests
import json
from abc import ABC, abstractmethod


class BaseNotifier(ABC):
    def __init__(self, webhook_url, secret=None):
        self.webhook_url = webhook_url
        self.secret = secret

    @abstractmethod
    def send_notification(self, title, content, diff_result=None):
        pass

    def _format_summary(self, diff_result):
        if not diff_result:
            return ""

        summary = diff_result.get("summary", {})
        info = diff_result.get("info", {})

        lines = [
            f"基准版本: {info.get('title_a', 'N/A')} v{info.get('version_a', 'N/A')}",
            f"对比版本: {info.get('title_b', 'N/A')} v{info.get('version_b', 'N/A')}",
            "",
            f"总变更数: {summary.get('total_changes', 0)}",
            f"破坏性变更: {summary.get('breaking_changes', 0)} ⚠️",
            f"非破坏性变更: {summary.get('non_breaking_changes', 0)}",
            f"新增接口: {summary.get('total_endpoints', {}).get('added', 0)}",
            f"删除接口: {summary.get('total_endpoints', {}).get('removed', 0)}",
            f"修改接口: {summary.get('total_endpoints', {}).get('modified', 0)}",
        ]

        changes = diff_result.get("changes", [])
        if changes:
            lines.append("")
            lines.append("关键变更:")
            breaking_changes = [c for c in changes if c.get("breaking")]
            for change in breaking_changes[:5]:
                lines.append(f"• {change.get('description', '')}")
            if len(breaking_changes) > 5:
                lines.append(f"• ... 还有 {len(breaking_changes) - 5} 条破坏性变更")

        return "\n".join(lines)

    def _post(self, payload, headers=None, url=None):
        if headers is None:
            headers = {"Content-Type": "application/json"}

        target_url = url if url else self.webhook_url

        try:
            response = requests.post(
                target_url,
                data=json.dumps(payload),
                headers=headers,
                timeout=10
            )
            response.raise_for_status()
            return True, response.text
        except Exception as e:
            return False, str(e)

    def dry_run(self, title, content, diff_result=None):
        return {
            "url": self.webhook_url,
            "has_secret": bool(self.secret),
            "webhook_url": self.webhook_url,
            "title": title,
            "content": content,
            "summary": self._format_summary(diff_result)
        }
