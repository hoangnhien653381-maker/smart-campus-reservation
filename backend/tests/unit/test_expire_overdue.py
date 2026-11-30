from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from config.constants import CHECKIN_GRACE_MINUTES
from reservations.models import Notification, Reservation, Violation
from reservations.services import expire_overdue
from rooms.models import Room


class ExpireOverdueTests(TestCase):
    def test_TC_CRON_AUTO_RELEASE_04(self):
        user = get_user_model().objects.create_user(username="late-student", password="test-password")
        room = Room.objects.create(name="Late Study Room", capacity=2)
        now = timezone.now()
        reservation = Reservation.objects.create(
            user=user,
            room=room,
            start_time=now - timedelta(minutes=CHECKIN_GRACE_MINUTES, seconds=1),
            end_time=now + timedelta(minutes=45),
        )

        self.assertEqual(expire_overdue(now), 1)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED_EXPIRED)
        self.assertEqual(Violation.objects.filter(reservation=reservation).count(), 1)
        self.assertEqual(
            Notification.objects.filter(
                reservation=reservation, kind=Notification.Kind.BOOKING_EXPIRED
            ).count(),
            1,
        )

        self.assertEqual(expire_overdue(now), 0)
        self.assertEqual(Violation.objects.filter(reservation=reservation).count(), 1)
        self.assertEqual(
            Notification.objects.filter(
                reservation=reservation, kind=Notification.Kind.BOOKING_EXPIRED
            ).count(),
            1,
        )
