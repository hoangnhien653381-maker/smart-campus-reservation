from django.urls import path

from .views import (
    AdminReportsView,
    CancelReservationView,
    MarkNotificationReadView,
    MyNotificationsView,
    QRCheckInView,
    ReservationCollectionView,
    ReservationQRView,
)


urlpatterns = [
    path("reservations", ReservationCollectionView.as_view(), name="reservations"),
    path("reservations/me", ReservationCollectionView.as_view(), name="my-reservations"),
    path("reservations/<int:reservation_id>/cancel", CancelReservationView.as_view(), name="cancel-reservation"),
    path("reservations/<int:reservation_id>/qr", ReservationQRView.as_view(), name="reservation-qr"),
    path("checkin/qr", QRCheckInView.as_view(), name="qr-checkin"),
    path("notifications/me", MyNotificationsView.as_view(), name="my-notifications"),
    path("notifications/<int:notification_id>/read", MarkNotificationReadView.as_view(), name="mark-notification-read"),
    path("admin/reports", AdminReportsView.as_view(), name="admin-reports"),
]
