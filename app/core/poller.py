import json
from datetime import datetime
from app import db
from app.models import PollingTask, ComparisonHistory
from app.core.parser import OpenAPIParser
from app.core.comparator import APIComparator
from app.core.whitelist import WhitelistManager
from app.core.reporter import ReportGenerator
from app.notifiers import NotificationManager
from app.utils.helpers import load_spec, compute_hash


class Poller:
    def __init__(self, app, config):
        self.app = app
        self.config = config
        self.whitelist_manager = WhitelistManager()
        self.whitelist_manager.load_from_config(config)
        self.notification_manager = NotificationManager(config)
        self.reporter = ReportGenerator()

    def poll_task(self, task_id):
        with self.app.app_context():
            task = PollingTask.query.get(task_id)
            if not task or not task.enabled:
                return {"success": False, "message": "Task not found or disabled"}

            try:
                current_spec = load_spec(task.source_url)
                current_hash = compute_hash(current_spec)

                task.last_polled_at = datetime.utcnow()

                if task.previous_spec_hash == current_hash:
                    db.session.commit()
                    return {
                        "success": True,
                        "changed": False,
                        "message": "No changes detected"
                    }

                has_changed = task.previous_spec_hash is not None

                if has_changed and task.previous_spec_content:
                    try:
                        previous_spec = json.loads(task.previous_spec_content)
                        diff_result = self._compare_and_notify(
                            task, previous_spec, current_spec
                        )
                    except Exception as e:
                        return {
                            "success": False,
                            "changed": True,
                            "error": f"Comparison failed: {str(e)}"
                        }

                task.previous_spec_hash = current_hash
                task.previous_spec_content = json.dumps(current_spec, ensure_ascii=False)
                task.last_changed_at = datetime.utcnow()
                db.session.commit()

                return {
                    "success": True,
                    "changed": has_changed,
                    "message": "Changes detected and processed" if has_changed else "First poll completed"
                }

            except Exception as e:
                db.session.rollback()
                return {
                    "success": False,
                    "error": str(e)
                }

    def _compare_and_notify(self, task, previous_spec, current_spec):
        comparator = APIComparator(
            previous_spec,
            current_spec,
            whitelist_manager=self.whitelist_manager
        )
        diff_result = comparator.compare()

        summary = diff_result.get("summary", {})
        history = ComparisonHistory(
            task_name=task.name,
            source_a=task.source_url + " (previous)",
            source_b=task.source_url,
            diff_result=diff_result,
            has_breaking_changes=summary.get("has_breaking_changes", False),
            breaking_changes_count=summary.get("breaking_changes", 0),
            non_breaking_changes_count=summary.get("non_breaking_changes", 0),
            total_changes_count=summary.get("total_changes", 0)
        )
        db.session.add(history)
        db.session.flush()

        if task.notify_on_change and summary.get("total_changes", 0) > 0:
            notify_result = self._send_notification(task, diff_result)
            history.notified = True
            history.notification_status = json.dumps(notify_result)

        db.session.commit()
        return diff_result

    def _send_notification(self, task, diff_result):
        summary = diff_result.get("summary", {})
        breaking = summary.get("breaking_changes", 0)

        if breaking > 0:
            title = f"⚠️ API 破坏性变更检测 - {task.name}"
            content = f"检测到 **{breaking}** 条破坏性变更，请及时关注！"
        else:
            title = f"ℹ️ API 变更检测 - {task.name}"
            content = f"检测到 {summary.get('total_changes', 0)} 条非破坏性变更。"

        channels = task.notify_channels or None
        return self.notification_manager.send_to_all(
            title, content, diff_result, channels=channels
        )

    def poll_all_tasks(self):
        with self.app.app_context():
            tasks = PollingTask.query.filter_by(enabled=True).all()
            results = []
            for task in tasks:
                result = self.poll_task(task.id)
                results.append({
                    "task_id": task.id,
                    "task_name": task.name,
                    **result
                })
            return results


def setup_scheduler(app, scheduler):
    config = app.config["CONFIG"]
    poller = Poller(app, config)

    interval = config.get("scheduler", {}).get("interval_minutes", 60)

    job_id = "api_polling_job"

    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)

    scheduler.add_job(
        func=poller.poll_all_tasks,
        trigger="interval",
        minutes=interval,
        id=job_id,
        replace_existing=True,
        next_run_time=datetime.utcnow()
    )

    return poller
