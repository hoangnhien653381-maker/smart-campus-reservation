from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from config.constants import QR_TTL_SECONDS
from core.exceptions import FunctionalException
from reservations.models import QRCheckInToken, Reservation
from reservations.qr import issue_qr_token, verify_qr_token
from rooms.models import Room


class QRTokenTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="qr-student", password="test-password")
        self.room = Room.objects.create(name="QR Lab", capacity=4)
        self.now = timezone.now()
        self.reservation = Reservation.objects.create(
            user=self.user,
            room=self.room,
            start_time=self.now + timedelta(minutes=5),
            end_time=self.now + timedelta(minutes=65),
        )

    def test_issue_and_consume_token_once(self):
        token = issue_qr_token(self.reservation, self.now)
        self.assertEqual(QRCheckInToken.objects.count(), 1)
        self.assertEqual(
            verify_qr_token(token, self.now + timedelta(seconds=1)),
            (self.reservation.pk, self.user.pk),
        )
        stored = QRCheckInToken.objects.get(reservation=self.reservation)
        self.assertIsNotNone(stored.used_at)
        with self.assertRaises(FunctionalException):
            verify_qr_token(token, self.now + timedelta(seconds=2))

    def test_expired_token_is_rejected(self):
        token = issue_qr_token(self.reservation, self.now)
        with self.assertRaises(FunctionalException):
            verify_qr_token(token, self.now + timedelta(seconds=QR_TTL_SECONDS))
        self.assertIsNone(QRCheckInToken.objects.get(reservation=self.reservation).used_at)

    def test_malformed_token_is_rejected(self):
        with self.assertRaises(FunctionalException):
            verify_qr_token("not.a.valid.jwt", self.now)
