from datetime import timedelta

from config.constants import CHECKIN_GRACE_MINUTES


def is_overlapping(start_a, end_a, start_b, end_b):
    return start_a < end_b and end_a > start_b


def is_expired(start_time, now, grace_minutes=CHECKIN_GRACE_MINUTES):
    return now > start_time + timedelta(minutes=grace_minutes)
