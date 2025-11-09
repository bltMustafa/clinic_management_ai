from datetime import timedelta

import pytz


def compute_event_times(appointment_dt, duration_hours=1, user_tz=None):
    """Convert UTC appointment datetime into user timezone start and end."""
    tz_name = user_tz or "UTC"
    try:
        tz = pytz.timezone(tz_name)
    except Exception:
        tz = pytz.UTC
        tz_name = "UTC"

    start_utc = appointment_dt
    if start_utc.tzinfo:
        start_utc = start_utc.astimezone(pytz.UTC)
    else:
        start_utc = pytz.UTC.localize(start_utc, is_dst=None)

    end_utc = appointment_dt + timedelta(hours=duration_hours)
    if end_utc.tzinfo:
        end_utc = end_utc.astimezone(pytz.UTC)
    else:
        end_utc = pytz.UTC.localize(end_utc, is_dst=None)

    start_local = start_utc.astimezone(tz)
    end_local = end_utc.astimezone(tz)

    return start_local.isoformat(), end_local.isoformat(), tz_name
