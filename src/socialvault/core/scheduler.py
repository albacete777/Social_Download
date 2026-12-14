from apscheduler.schedulers.background import BackgroundScheduler


class Scheduler:
    def __init__(self, monitor, interval_seconds: int, updates_report=None):
        self.scheduler = BackgroundScheduler()
        self.check = monitor if callable(monitor) else monitor.check_all
        self.interval = interval_seconds
        self.updates_report = updates_report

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
        self.scheduler.start()

    def shutdown(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=True)
