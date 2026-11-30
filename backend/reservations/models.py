from django.conf import settings
from django.db import models

from rooms.models import Room


class Reservation(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Đã xác nhận"
        CHECKED_IN = "CHECKED_IN", "Đã check-in"
        CANCELLED_EXPIRED = "CANCELLED_EXPIRED", "Hủy do quá hạn"
        COMPLETED = "COMPLETED", "Hoàn thành"
        CANCELLED = "CANCELLED", "Đã hủy"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reservations")
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="reservations")
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_time"]
        indexes = [models.Index(fields=["room", "start_time", "end_time"], name="res_room_time_idx")]

    def __str__(self):
        return f"{self.room} · {self.user} · {self.start_time:%Y-%m-%d %H:%M}"


class ReservationResource(models.Model):
    reservation = models.ForeignKey(
        Reservation, on_delete=models.CASCADE, related_name="reserved_resources"
    )
    resource = models.ForeignKey(
        "rooms.HardwareResource", on_delete=models.CASCADE, related_name="allocations"
    )
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["reservation", "resource"], name="reservation_resource_uniq"
            ),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="reservation_resource_qty_positive"),
        ]

    def __str__(self):
        return f"{self.reservation_id}: {self.resource} × {self.quantity}"


class QRCheckInToken(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="qr_tokens")
    jti = models.CharField(max_length=32, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Violation(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="violations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="violations")
    reason = models.CharField(max_length=255)
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-logged_at"]


class Notification(models.Model):
    class Kind(models.TextChoices):
        BOOKING_CONFIRMED = "BOOKING_CONFIRMED", "Đặt phòng thành công"
        BOOKING_CANCELLED = "BOOKING_CANCELLED", "Đã hủy lượt đặt"
        CHECKIN_SUCCESS = "CHECKIN_SUCCESS", "Check-in thành công"
        BOOKING_EXPIRED = "BOOKING_EXPIRED", "Lượt đặt quá hạn"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=24, choices=Kind.choices)
    title = models.CharField(max_length=120)
    message = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "reservation", "kind"],
                name="notification_user_res_kind_uniq",
            )
        ]
        indexes = [models.Index(fields=["user", "read_at", "created_at"], name="notif_user_read_idx")]

    def __str__(self):
        return f"{self.user}: {self.title}"
