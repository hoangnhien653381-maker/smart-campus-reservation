from django.urls import path
from django.views.generic import RedirectView

from . import views


urlpatterns = [
    path("", RedirectView.as_view(pattern_name="rooms-page", permanent=False)),
    path("login/", views.login_page, name="login-page"),
    path("rooms/", views.rooms_page, name="rooms-page"),
    path("my/", views.my_reservations_page, name="my-reservations-page"),
    path("qr/<int:reservation_id>/", views.qr_ticket_page, name="qr-ticket-page"),
    path("checkin/", views.checkin_scanner_page, name="checkin-scanner-page"),
    path("admin-dashboard/", views.admin_dashboard_page, name="admin-dashboard-page"),
    path("admin-resources/", views.resource_admin_page, name="admin-resources-page"),
]
