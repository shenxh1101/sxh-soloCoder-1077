from app.notifiers.base import BaseNotifier


class WeChatWorkNotifier(BaseNotifier):
    def __init__(self, webhook_url, secret=None):
        super().__init__(webhook_url, secret)

    def send_notification(self, title, content, diff_result=None):
        summary = self._format_summary(diff_result)
        full_content = f"{content}\n\n{summary}".strip()

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": f"## {title}\n\n{full_content}"
            }
        }

        return self._post(payload)

    def dry_run(self, title, content, diff_result=None):
        summary = self._format_summary(diff_result)
        full_content = f"{content}\n\n{summary}".strip()

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": f"## {title}\n\n{full_content}"
            }
        }

        return {
            "url": self.webhook_url,
            "payload": payload,
            "has_secret": bool(self.secret),
            "webhook_url": self.webhook_url,
            "secret_supported": False
        }
