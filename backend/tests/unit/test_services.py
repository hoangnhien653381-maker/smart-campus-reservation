from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from core.exceptions import FunctionalException
from reservations.models import Reservation, ReservationResource, Violation
from reservations.qr import issue_qr_token
from reservations.services import (
    cancel_reservation,
    checkin_with_qr,
    create_reservation,
    expire_overdue,
    room_occupancy_report,
)
from rooms.models import HardwareResource, Room


class ReservationServiceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="service-student", password="test-password")
        self.other_user = get_user_model().objects.create_user(username="other-student", password="test-password")
        self.room = Room.objects.create(name="Service Study Room", capacity=4)
        self.now = timezone.now()
        next_day = timezone.localdate() + timedelta(days=1)
        self.start = timezone.make_aware(datetime.combine(next_day, time(hour=9)))
        self.end = self.start + timedelta(hours=1)

    def test_create_reservation_success_and_conflict(self):
        created = create_reservation(self.user, self.room.pk, self.start, self.end, self.now)
        self.assertEqual(created.status, Reservation.Status.CONFIRMED)
        with self.assertRaises(FunctionalException) as caught:
            create_reservation(self.other_user, self.room.pk, self.start, self.end, self.now)
        self.assertEqual(caught.exception.status_code, 409)

    def test_create_reservation_holds_selected_resources(self):
        projector = HardwareResource.objects.create(
            room=self.room,
            name="Service Projector",
            category="Display",
            total_quantity=2,
            operational_quantity=2,
        )
        created = create_reservation(
            self.user,
            self.room.pk,
            self.start,
            self.end,
            self.now,
            resources=[{"resource_id": projector.pk, "quantity": 2}],
        )
        allocation = ReservationResource.objects.get(reservation=created)
        self.assertEqual(allocation.resource, projector)
        self.assertEqual(allocation.quantity, 2)
        with self.assertRaises(FunctionalException):
            create_reservation(
                self.other_user,
                self.room.pk,
                self.start,
                self.end,
                self.now,
                resources=[{"resource_id": projector.pk, "quantity": 1}],
            )
        with self.assertRaises(FunctionalException):
            create_reservation(
                self.user,
                self.room.pk,
                self.end,
                self.end + timedelta(hours=1),
                self.now,
                resources=[{"resource_id": projector.pk + 100, "quantity": 1}],
            )

    def test_create_rejects_maintenance_missing_room_and_invalid_window(self):
        self.room.status = Room.Status.MAINTENANCE
        self.room.save(update_fields=["status"])
        with self.assertRaises(FunctionalException):
            create_reservation(self.user, self.room.pk, self.start, self.end, self.now)
        self.room.status = Room.Status.AVAILABLE
        self.room.save(update_fields=["status"])
        with self.assertRaises(FunctionalException) as missing:
            create_reservation(self.user, self.room.pk + 100, self.start, self.end, self.now)
        self.assertEqual(missing.exception.status_code, 404)
        with self.assertRaises(FunctionalException):
            create_reservation(self.user, self.room.pk, self.end, self.start, self.now)
        with self.assertRaises(FunctionalException):
            create_reservation(self.user, self.room.pk, self.now, self.end, self.now)
        outside_hours = timezone.make_aware(datetime.combine(self.start.date(), time(hour=6)))
        with self.assertRaises(FunctionalException):
            create_reservation(self.user, self.room.pk, outside_hours, outside_hours + timedelta(hours=1), self.now)

    def test_cancel_only_confirmed_reservation(self):
        reservation = Reservation.objects.create(
            user=self.user, room=self.room, start_time=self.start, end_time=self.end
        )
        result = cancel_reservation(reservation)
        self.assertEqual(result.status, Reservation.Status.CANCELLED)
        with self.assertRaises(FunctionalException):
            cancel_reservation(result)

    def test_checkin_success_wrong_owner_rolls_back_and_too_early(self):
        now = timezone.now()
        reservation = Reservation.objects.create(
            user=self.user, room=self.room, start_time=now, end_time=now + timedelta(hours=1)
        )
        token = issue_qr_token(reservation, now)
        with self.assertRaises(FunctionalException) as caught:
            checkin_with_qr(token, now, self.other_user.pk)
        self.assertEqual(caught.exception.status_code, 403)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CONFIRMED)
        result = checkin_with_qr(token, now, self.user.pk)
        self.assertEqual(result.status, Reservation.Status.CHECKED_IN)

        future_start = now + timedelta(hours=2)
        future_reservation = Reservation.objects.create(
            user=self.user, room=self.room, start_time=future_start,
            end_time=future_start + timedelta(hours=1),
        )
        future_token = issue_qr_token(future_reservation, now)
        with self.assertRaises(FunctionalException):
            checkin_with_qr(future_token, now, self.user.pk)
        future_reservation.refresh_from_db()
        self.assertEqual(future_reservation.status, Reservation.Status.CONFIRMED)

    def test_expire_completes_checked_in_reservations(self):
        reservation = Reservation.objects.create(
            user=self.user,
            room=self.room,
            start_time=self.now - timedelta(hours=2),
            end_time=self.now - timedelta(minutes=1),
            status=Reservation.Status.CHECKED_IN,
        )
        self.assertEqual(expire_overdue(self.now), 0)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.COMPLETED)
        self.assertEqual(Violation.objects.count(), 0)

    def test_occupancy_report_aggregates_and_excludes_maintenance_hours(self):
        report_day = self.start.date()
        Reservation.objects.create(
            user=self.user, room=self.room, start_time=self.start, end_time=self.end
        )
        maintenance = Room.objects.create(
            name="Maintenance Room", capacity=2, status=Room.Status.MAINTENANCE
        )
        report = room_occupancy_report(report_day, report_day)
        room_result = next(item for item in report if item["room_id"] == self.room.pk)
        maintenance_result = next(item for item in report if item["room_id"] == maintenance.pk)
        self.assertEqual(room_result["reservation_count"], 1)
        self.assertEqual(room_result["reserved_hours"], 1)
        self.assertEqual(room_result["available_hours"], 14)
        self.assertGreater(room_result["occupancy_rate"], 0)
        self.assertEqual(maintenance_result["available_hours"], 0)
        self.assertEqual(maintenance_result["occupancy_rate"], 0)
