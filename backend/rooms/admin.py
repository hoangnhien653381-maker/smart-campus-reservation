from django.contrib import admin

from .models import HardwareResource, Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("name", "capacity", "status")
    list_filter = ("status",)
    search_fields = ("name",)
    list_editable = ("status",)


@admin.register(HardwareResource)
class HardwareResourceAdmin(admin.ModelAdmin):
    list_display = (
        "name", "category", "room", "total_quantity", "operational_quantity", "status", "updated_at"
    )
    list_filter = ("category", "status", "room")
    search_fields = ("name", "category", "room__name", "notes")
    list_editable = ("operational_quantity", "status")
    readonly_fields = ("updated_at",)
