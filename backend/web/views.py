from django.shortcuts import render


def login_page(request):
    return render(request, "web/login.html")


def rooms_page(request):
    return render(request, "web/rooms.html")


def my_reservations_page(request):
    return render(request, "web/my_reservations.html")


def qr_ticket_page(request, reservation_id):
    return render(request, "web/qr_ticket.html", {"reservation_id": reservation_id})


def checkin_scanner_page(request):
    return render(request, "web/checkin_scanner.html")


def admin_dashboard_page(request):
    return render(request, "web/admin_dashboard.html")


def resource_admin_page(request):
    return render(request, "web/resource_admin.html")
