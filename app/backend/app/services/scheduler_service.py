class AppRefreshScheduler:
    """Small placeholder for app-open refresh scheduling.

    The frontend triggers refreshes in the MVP. This class documents the backend
    extension point for APScheduler without running background jobs while closed.
    """

    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None
