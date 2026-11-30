from django.db import models
from django.db.models import F, Q


class Room(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Sẵn sàng"
        MAINTENANCE = "MAINTENANCE", "Bảo trì"

    name = models.CharField(max_length=120, unique=True)
    capacity = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class HardwareResource(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Đang sử dụng được"
        MAINTENANCE = "MAINTENANCE", "Bảo trì"

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="hardware_resources")
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=80)
    total_quantity = models.PositiveSmallIntegerField()
    operational_quantity = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)
    notes = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["room__name", "category", "name"]
        constraints = [
            models.UniqueConstraint(fields=["room", "name"], name="room_resource_name_uniq"),
            models.CheckConstraint(
                condition=Q(operational_quantity__lte=F("total_quantity")),
                name="room_resource_qty_valid",
            ),
        ]

    def __str__(self):
        return f"{self.room}: {self.name}"
