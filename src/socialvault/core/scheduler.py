from apscheduler.schedulers.background import BackgroundScheduler


class Scheduler:
    def __init__(
        self,
        monitor,
        interval_seconds: int,
        updates_report=None,
        backup_job=None,
        backup_interval_hours: int = 24,
    ):
        self.scheduler = BackgroundScheduler()
        self.check = monitor if callable(monitor) else monitor.check_all
        self.interval = interval_seconds
        self.updates_report = updates_report
        self.backup_job = backup_job
        self.backup_interval_hours = max(1, int(backup_interval_hours))

    def start(self):
        self.scheduler.add_job(
            self.check,
            "interval",
            seconds=self.interval,
            id="monitor",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        if self.updates_report:
            self.scheduler.add_job(
                self.updates_report,
                "interval",
                hours=1,
                id="discord_updates_report",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
        if self.backup_job:
            self.scheduler.add_job(
                self.backup_job,
                "interval",
                hours=self.backup_interval_hours,
                id="database_backup",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
        self.scheduler.start()

    def shutdown(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=True)
