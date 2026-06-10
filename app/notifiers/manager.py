from app.notifiers.dingtalk import DingTalkNotifier
from app.notifiers.feishu import FeishuNotifier
from app.notifiers.wechat_work import WeChatWorkNotifier


class NotificationManager:
    def __init__(self, config=None):
        self.notifiers = {}
        if config:
            self.load_from_config(config)

    def load_from_config(self, config):
        webhooks = config.get("webhooks", {})

        if webhooks.get("dingtalk", {}).get("enabled"):
            dt_config = webhooks["dingtalk"]
            self.notifiers["dingtalk"] = DingTalkNotifier(
                webhook_url=dt_config["webhook_url"],
                secret=dt_config.get("secret")
            )

        if webhooks.get("feishu", {}).get("enabled"):
            fs_config = webhooks["feishu"]
            self.notifiers["feishu"] = FeishuNotifier(
                webhook_url=fs_config["webhook_url"],
                secret=fs_config.get("secret")
            )

        if webhooks.get("wechat_work", {}).get("enabled"):
            ww_config = webhooks["wechat_work"]
            self.notifiers["wechat_work"] = WeChatWorkNotifier(
                webhook_url=ww_config["webhook_url"],
                secret=ww_config.get("secret")
            )

    def add_notifier(self, name, notifier):
        self.notifiers[name] = notifier

    def remove_notifier(self, name):
        if name in self.notifiers:
            del self.notifiers[name]

    def send_to_all(self, title, content, diff_result=None, channels=None):
        results = {}
        target_notifiers = self.notifiers

        if channels:
            target_notifiers = {
                name: notifier
                for name, notifier in self.notifiers.items()
                if name in channels
            }

        for name, notifier in target_notifiers.items():
            try:
                success, response = notifier.send_notification(title, content, diff_result)
                results[name] = {
                    "success": success,
                    "response": response
                }
            except Exception as e:
                results[name] = {
                    "success": False,
                    "error": str(e)
                }

        return results

    def send_to_channel(self, channel, title, content, diff_result=None):
        if channel not in self.notifiers:
            return {"success": False, "error": f"Channel {channel} not found"}

        try:
            success, response = self.notifiers[channel].send_notification(
                title, content, diff_result
            )
            return {"success": success, "response": response}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_available_channels(self):
        return list(self.notifiers.keys())

    def dry_run_all(self, title, content, diff_result=None, channels=None):
        results = {}
        target_notifiers = self.notifiers

        if channels:
            target_notifiers = {
                name: notifier
                for name, notifier in self.notifiers.items()
                if name in channels
            }

        for name, notifier in target_notifiers.items():
            try:
                result = notifier.dry_run(title, content, diff_result)
                results[name] = {
                    "success": True,
                    "result": result
                }
            except Exception as e:
                results[name] = {
                    "success": False,
                    "error": str(e)
                }

        return results

    def dry_run_channel(self, channel, title, content, diff_result=None):
        if channel not in self.notifiers:
            return {"success": False, "error": f"Channel {channel} not found"}

        try:
            result = self.notifiers[channel].dry_run(title, content, diff_result)
            return {"success": True, "result": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
