"""Calculate exact UTC trigger candidates without activating a schedule."""
from datetime import datetime, timedelta, timezone


def trial_slots(deadline, window_hours, *, minute=47):
    if deadline.utcoffset() is None or not 1 <= window_hours <= 24 or not 0 <= minute <= 59:
        raise ValueError("A valid UTC deadline window and cron minute are required")
    deadline = deadline.astimezone(timezone.utc)
    opening = deadline - timedelta(hours=window_hours)
    slot = opening.replace(minute=minute, second=0, microsecond=0)
    if slot < opening:
        slot += timedelta(hours=1)
    while slot < deadline:
        yield slot
        slot += timedelta(hours=1)


def monthly_budget(days, trials, settlement_retries, *, minutes_per_job=2, daily=1):
    if min(days, settlement_retries, minutes_per_job, daily) < 0:
        raise ValueError("Schedule counts cannot be negative")
    slots = {slot for trial in trials for slot in trial}
    count = days * daily + len(slots) + settlement_retries
    return {"job_starts": count, "assumed_minutes": count * minutes_per_job}
