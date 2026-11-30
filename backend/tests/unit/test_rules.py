from datetime import datetime, timedelta, timezone as datetime_timezone

from django.test import SimpleTestCase

from config.constants import CHECKIN_GRACE_MINUTES
from reservations.rules import is_expired, is_overlapping


class ReservationRulesTests(SimpleTestCase):
    def test_is_overlapping_boundaries_and_shapes(self):
        base = datetime(2030, 5, 10, 9, tzinfo=datetime_timezone.utc)
        hour = timedelta(hours=1)
        cases = (
            ("touching boundary", base, base + hour, base + hour, base + 2 * hour, False),
            ("nested", base, base + 3 * hour, base + hour, base + 2 * hour, True),
            ("identical", base, base + hour, base, base + hour, True),
            ("separate", base, base + hour, base + 2 * hour, base + 3 * hour, False),
            ("partial overlap", base, base + 2 * hour, base + hour, base + 3 * hour, True),
        )
        for label, start_a, end_a, start_b, end_b, expected in cases:
            with self.subTest(case=label):
                self.assertEqual(is_overlapping(start_a, end_a, start_b, end_b), expected)

    def test_is_expired_at_grace_boundary(self):
        start = datetime(2030, 5, 10, 9, tzinfo=datetime_timezone.utc)
        grace_end = start + timedelta(minutes=CHECKIN_GRACE_MINUTES)
        cases = (
            ("before boundary", grace_end - timedelta(seconds=1), False),
            ("at boundary", grace_end, False),
            ("one second late", grace_end + timedelta(seconds=1), True),
        )
        for label, current_time, expected in cases:
            with self.subTest(case=label):
                self.assertEqual(is_expired(start, current_time), expected)
