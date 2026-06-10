import time
import hmac
import hashlib
import base64
from app.notifiers.base import BaseNotifier


class FeishuNotifier(BaseNotifier):
    def __init__(self, webhook_url, secret=None):
        super().__init__(webhook_url, secret)

    def _generate_sign(self):
        if not self.secret:
            return None

        timestamp = str(int(time.time()))
        string_to_sign = f"{timestamp}\n{self.secret}"
        hmac_code = hmac.new(
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256
        ).digest()
        sign = base64.b64encode(hmac_code).decode("utf-8")
        return timestamp, sign

    def send_notification(self, title, content, diff_result=None):
        summary = self._format_summary(diff_result)
        full_content = f"{content}\n\n{summary}".strip()

        payload = {
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": title
                    },
                    "template": "red" if diff_result and diff_result.get("summary", {}).get("breaking_changes", 0) > 0 else "blue"
                },
                "elements": [
                    {
                        "tag": "markdown",
                        "content": full_content
                    }
                ]
            }
        }

        if self.secret:
            timestamp, sign = self._generate_sign()
            payload["timestamp"] = timestamp
            payload["sign"] = sign

        return self._post(payload)

    def dry_run(self, title, content, diff_result=None):
        summary = self._format_summary(diff_result)
        full_content = f"{content}\n\n{summary}".strip()

        payload = {
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": title
                    },
                    "template": "red" if diff_result and diff_result.get("summary", {}).get("breaking_changes", 0) > 0 else "blue"
                },
                "elements": [
                    {
                        "tag": "markdown",
                        "content": full_content
                    }
                ]
            }
        }

        if self.secret:
            timestamp, sign = self._generate_sign()
            payload["timestamp"] = timestamp
            payload["sign"] = sign

        return {
            "url": self.webhook_url,
            "payload": payload,
            "has_secret": bool(self.secret),
            "webhook_url": self.webhook_url,
            "secret_in_payload": True
        }
