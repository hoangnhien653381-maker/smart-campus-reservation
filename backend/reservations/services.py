from datetime import datetime, time, timedelta

from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.utils import timezone
from rest_framework import status

from config.constants import (
    CHECKIN_GRACE_MINUTES,
    OCCUPANCY_PERCENT_MULTIPLIER,
    OPERATING_END_HOUR,
    OPERATING_START_HOUR,
    REPORT_DECIMAL_PLACES,
    SECONDS_PER_HOUR,
)
from core.exceptions import FunctionalException
from rooms.models import HardwareResource, Room
from .models import Notification, Reservation, ReservationResource, Violation
from .qr import verify_qr_token
from .rules import is_expired, is_overlapping


ACTIVE_STATUSES = (Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN)


def _create_reservation_notification(reservation, kind, title, message):
    return Notification.objects.get_or_create(
        user_id=reservation.user_id,
        reservation=reservation,
        kind=kind,
        defaults={"title": title, "message": message},
    )[0]


def _validate_reservation_window(start_time, end_time, current_time):
    if end_time <= start_time:
        raise FunctionalException(
            "Thời điểm kết thúc phải sau thời điểm bắt đầu.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if start_time <= current_time:
        raise FunctionalException(
            "Chỉ có thể đặt phòng trong tương lai.", status_code=status.HTTP_400_BAD_REQUEST
        )
    local_start = timezone.localtime(start_time)
    local_end = timezone.localtime(end_time)
    if local_start.date() != local_end.date():
        raise FunctionalException(
            "Lượt đặt phải nằm trong cùng một ngày.", status_code=status.HTTP_400_BAD_REQUEST
        )
    if (
        local_start.time() < time(OPERATING_START_HOUR)
        or local_end.time() > time(OPERATING_END_HOUR)
    ):
        raise FunctionalException(
            f"Giờ hoạt động là {OPERATING_START_HOUR:02d}:00–{OPERATING_END_HOUR:02d}:00 theo giờ Việt Nam.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


def create_reservation(user, room_id, start_time, end_time, now=None, resources=None):
    current_time = now or timezone.now()
    _validate_reservation_window(start_time, end_time, current_time)
    requested_resources = resources or []
    requested_ids = [item["resource_id"] for item in requested_resources]
    if len(requested_ids) != len(set(requested_ids)):
        raise FunctionalException(
            "Mỗi thiết bị chỉ được chọn một lần.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    with transaction.atomic():
        try:
            room = Room.objects.select_for_update().get(pk=room_id)
        except Room.DoesNotExist as exc:
            raise FunctionalException(
                "Không tìm thấy phòng.", status_code=status.HTTP_404_NOT_FOUND
            ) from exc
        if room.status != Room.Status.AVAILABLE:
            raise FunctionalException("Phòng hiện đang bảo trì.")
        candidates = Reservation.objects.filter(
            room=room,
            status__in=ACTIVE_STATUSES,
            start_time__lt=end_time,
            end_time__gt=start_time,
        )
        if any(
            is_overlapping(start_time, end_time, reservation.start_time, reservation.end_time)
            for reservation in candidates
        ):
            raise FunctionalException("Phòng đã có người đặt trong khung giờ này.")

        locked_resources = list(
            HardwareResource.objects.select_for_update()
            .filter(pk__in=requested_ids, room=room)
            .order_by("pk")
        )
        if len(locked_resources) != len(requested_ids):
            raise FunctionalException(
                "Thiết bị đã chọn không thuộc phòng này.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        resources_by_id = {resource.pk: resource for resource in locked_resources}
        for item in requested_resources:
            resource = resources_by_id[item["resource_id"]]
            if resource.status != HardwareResource.Status.AVAILABLE:
                raise FunctionalException(f"{resource.name} hiện đang bảo trì.")
            already_reserved = ReservationResource.objects.filter(
                resource=resource,
                reservation__status__in=ACTIVE_STATUSES,
                reservation__start_time__lt=end_time,
                reservation__end_time__gt=start_time,
            ).aggregate(total=Sum("quantity"))["total"] or 0
            if item["quantity"] > resource.operational_quantity - already_reserved:
                raise FunctionalException(
                    f"Số lượng {resource.name} còn lại không đủ cho khung giờ này."
                )
        reservation = Reservation.objects.create(
            user=user, room=room, start_time=start_time, end_time=end_time
        )
        ReservationResource.objects.bulk_create(
            [
                ReservationResource(
                    reservation=reservation,
                    resource=resources_by_id[item["resource_id"]],
                    quantity=item["quantity"],
                )
                for item in requested_resources
            ]
        )
        _create_reservation_notification(
            reservation,
            Notification.Kind.BOOKING_CONFIRMED,
            "Đặt phòng thành công",
            f"Bạn đã đặt {room.name} thành công.",
        )
        return reservation


def cancel_reservation(reservation):
    with transaction.atomic():
        locked = Reservation.objects.select_for_update().get(pk=reservation.pk)
        if locked.status != Reservation.Status.CONFIRMED:
            raise FunctionalException("Chỉ có thể hủy lượt đặt đang được xác nhận.")
        locked.status = Reservation.Status.CANCELLED
        locked.save(update_fields=["status"])
        _create_reservation_notification(
            locked,
            Notification.Kind.BOOKING_CANCELLED,
            "Đã hủy lượt đặt",
            f"Lượt đặt {locked.room.name} của bạn đã được hủy.",
        )
        return locked


def checkin_with_qr(token, now=None, expected_user_id=None):
    current_time = now or timezone.now()
    with transaction.atomic():
        reservation_id, user_id = verify_qr_token(token, current_time)
        if expected_user_id is not None and expected_user_id != user_id:
            raise FunctionalException(
                "Vé QR này không thuộc tài khoản hiện tại.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        try:
            reservation = Reservation.objects.select_for_update().get(pk=reservation_id)
        except Reservation.DoesNotExist as exc:
            raise FunctionalException(
                "Không tìm thấy lượt đặt.", status_code=status.HTTP_404_NOT_FOUND
            ) from exc
        if reservation.user_id != user_id:
            raise FunctionalException(
                "Thông tin chủ vé QR không hợp lệ.", status_code=status.HTTP_400_BAD_REQUEST
            )
        if reservation.status != Reservation.Status.CONFIRMED:
            raise FunctionalException("Lượt đặt không ở trạng thái có thể check-in.")
        grace_end = reservation.start_time + timedelta(minutes=CHECKIN_GRACE_MINUTES)
        if not reservation.start_time <= current_time <= grace_end:
            raise FunctionalException(
                f"Chỉ check-in từ giờ bắt đầu đến {CHECKIN_GRACE_MINUTES} phút sau đó.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        reservation.status = Reservation.Status.CHECKED_IN
        reservation.save(update_fields=["status"])
        _create_reservation_notification(
            reservation,
            Notification.Kind.CHECKIN_SUCCESS,
            "Check-in thành công",
            f"Bạn đã check-in tại {reservation.room.name}.",
        )
        return reservation


def expire_overdue(now=None):
    current_time = now or timezone.now()
    expired_count = 0
    overdue = Reservation.objects.filter(status=Reservation.Status.CONFIRMED).only(
        "id", "user_id", "start_time", "status"
    )
    for candidate in overdue:
        with transaction.atomic():
            try:
                reservation = Reservation.objects.select_for_update().get(pk=candidate.pk)
            except Reservation.DoesNotExist:
                continue
            if reservation.status != Reservation.Status.CONFIRMED or not is_expired(
                reservation.start_time, current_time
            ):
                continue
            reservation.status = Reservation.Status.CANCELLED_EXPIRED
            reservation.save(update_fields=["status"])
            Violation.objects.get_or_create(
                reservation=reservation,
                user_id=reservation.user_id,
                reason=f"Không check-in trong vòng {CHECKIN_GRACE_MINUTES} phút kể từ giờ bắt đầu.",
            )
            _create_reservation_notification(
                reservation,
                Notification.Kind.BOOKING_EXPIRED,
                "Lượt đặt đã quá hạn",
                f"Lượt đặt {reservation.room.name} bị hủy do bạn chưa check-in đúng hạn.",
            )
            expired_count += 1

    Reservation.objects.filter(
        status=Reservation.Status.CHECKED_IN, end_time__lte=current_time
    ).update(status=Reservation.Status.COMPLETED)
    return expired_count


def room_occupancy_report(from_date, to_date):
    day_count = (to_date - from_date).days + 1
    window_start = timezone.make_aware(datetime.combine(from_date, time.min))
    window_end = timezone.make_aware(datetime.combine(to_date + timedelta(days=1), time.min))
    report_statuses = ACTIVE_STATUSES + (Reservation.Status.COMPLETED,)
    rooms = Room.objects.annotate(
        reservation_count=Count(
            "reservations",
            filter=Q(
                reservations__status__in=report_statuses,
                reservations__start_time__lt=window_end,
                reservations__end_time__gt=window_start,
            ),
        )
    ).order_by("name")
    report = []
    available_seconds = day_count * (OPERATING_END_HOUR - OPERATING_START_HOUR) * SECONDS_PER_HOUR
    for room in rooms:
        reservations = Reservation.objects.filter(
            room=room,
            status__in=ACTIVE_STATUSES + (Reservation.Status.COMPLETED,),
            start_time__lt=window_end,
            end_time__gt=window_start,
        )
        duration = reservations.aggregate(
            total=Sum(F("end_time") - F("start_time"))
        )["total"]
        booked_seconds = duration.total_seconds() if duration else 0
        report.append(
            {
                "room_id": room.pk,
                "room_name": room.name,
                "reservation_count": room.reservation_count,
                "reserved_hours": round(
                    booked_seconds / SECONDS_PER_HOUR, REPORT_DECIMAL_PLACES
                ),
                "available_hours": round(
                    (available_seconds if room.status == Room.Status.AVAILABLE else 0)
                    / SECONDS_PER_HOUR, REPORT_DECIMAL_PLACES
                ),
                "occupancy_rate": round(
                    min(
                        booked_seconds / available_seconds * OCCUPANCY_PERCENT_MULTIPLIER,
                        OCCUPANCY_PERCENT_MULTIPLIER,
                    ), REPORT_DECIMAL_PLACES
                ) if available_seconds and room.status == Room.Status.AVAILABLE else 0,
            }
        )
    return report
