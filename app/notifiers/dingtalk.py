import time
import hmac
import hashlib
import base64
import urllib.parse
from app.notifiers.base import BaseNotifier


class DingTalkNotifier(BaseNotifier):
    def __init__(self, webhook_url, secret=None):
        super().__init__(webhook_url, secret)

    def _generate_sign(self):
        if not self.secret:
            return None, None

        timestamp = str(round(time.time() * 1000))
        secret_enc = self.secret.encode("utf-8")
        string_to_sign = f"{timestamp}\n{self.secret}"
        string_to_sign_enc = string_to_sign.encode("utf-8")
        hmac_code = hmac.new(secret_enc, string_to_sign_enc, digestmod=hashlib.sha256).digest()
        sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
        return timestamp, sign

    def _build_signed_url(self):
        url = self.webhook_url
        timestamp, sign = self._generate_sign()
        if timestamp and sign:
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}timestamp={timestamp}&sign={sign}"
        return url

    def send_notification(self, title, content, diff_result=None):
        summary = self._format_summary(diff_result)
        full_content = f"{content}\n\n{summary}".strip()

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": title,
                "text": f"# {title}\n\n{full_content}"
            }
        }

        url = self._build_signed_url()
        return self._post(payload, url=url)

    def dry_run(self, title, content, diff_result=None):
        summary = self._format_summary(diff_result)
        full_content = f"{content}\n\n{summary}".strip()

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": title,
                "text": f"# {title}\n\n{full_content}"
            }
        }

        url = self._build_signed_url()
        return {
            "url": url,
            "payload": payload,
            "has_secret": bool(self.secret),
            "webhook_url": self.webhook_url
        }
