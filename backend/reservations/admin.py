from django.contrib import admin

from .models import Notification, QRCheckInToken, Reservation, ReservationResource, Violation


class ReservationResourceInline(admin.TabularInline):
    model = ReservationResource
    readonly_fields = ("resource", "quantity")
    extra = 0
    max_num = 0

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "room", "start_time", "end_time", "status", "created_at")
    list_filter = ("status", "room")
    search_fields = ("user__username", "room__name")
    date_hierarchy = "start_time"
    inlines = (ReservationResourceInline,)


@admin.register(QRCheckInToken)
class QRCheckInTokenAdmin(admin.ModelAdmin):
    list_display = ("jti", "reservation", "expires_at", "used_at", "created_at")
    list_filter = ("expires_at", "used_at")
    search_fields = ("jti", "reservation__user__username")
    readonly_fields = ("jti", "created_at")


@admin.register(Violation)
class ViolationAdmin(admin.ModelAdmin):
    list_display = ("reservation", "user", "reason", "logged_at")
    list_filter = ("logged_at",)
    search_fields = ("user__username", "reason", "reservation__room__name")
    readonly_fields = ("logged_at",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "user", "reservation", "created_at", "read_at")
    list_filter = ("kind", "read_at", "created_at")
    search_fields = ("user__username", "title", "message", "reservation__room__name")
    readonly_fields = ("created_at",)
