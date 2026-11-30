from datetime import datetime, time, timedelta

from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from config.constants import (
    NOTIFICATION_DISPLAY_LIMIT,
    NOTIFICATION_POLL_INTERVAL_SECONDS,
    OPERATING_END_HOUR,
    OPERATING_START_HOUR,
    QR_TTL_SECONDS,
)
from core.exceptions import FunctionalException
from .models import Notification, Reservation, Violation
from .qr import issue_qr_token
from .serializers import (
    CheckInSerializer,
    NotificationSerializer,
    ReportQuerySerializer,
    ReservationCreateSerializer,
    ReservationSerializer,
)
from .services import (
    cancel_reservation,
    checkin_with_qr,
    create_reservation,
    room_occupancy_report,
)


class ReservationCollectionView(APIView):
    def get(self, request):
        reservations = Reservation.objects.filter(user=request.user).select_related("room").prefetch_related(
            "reserved_resources__resource"
        )
        return Response(ReservationSerializer(reservations, many=True).data)

    def post(self, request):
        serializer = ReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reservation = create_reservation(request.user, **serializer.validated_data)
        return Response(ReservationSerializer(reservation).data, status=status.HTTP_201_CREATED)


class CancelReservationView(APIView):
    def post(self, request, reservation_id):
        reservation = get_object_or_404(
            Reservation.objects.filter(user=request.user), pk=reservation_id
        )
        reservation = cancel_reservation(reservation)
        return Response(ReservationSerializer(reservation).data)


class ReservationQRView(APIView):
    def get(self, request, reservation_id):
        reservation = get_object_or_404(
            Reservation.objects.select_related("user").filter(user=request.user),
            pk=reservation_id,
        )
        if reservation.status != Reservation.Status.CONFIRMED:
            raise FunctionalException("Chỉ cấp vé QR cho lượt đặt đã xác nhận.")
        now = timezone.now()
        token = issue_qr_token(reservation, now)
        return Response(
            {
                "token": token,
                "expires_at": (now + timedelta(seconds=QR_TTL_SECONDS)).isoformat(),
                "ttl_seconds": QR_TTL_SECONDS,
            }
        )


class QRCheckInView(APIView):
    def post(self, request):
        serializer = CheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reservation = checkin_with_qr(
            serializer.validated_data["token"],
            expected_user_id=None if request.user.is_staff else request.user.pk,
        )
        return Response(ReservationSerializer(reservation).data)


class MyNotificationsView(APIView):
    def get(self, request):
        notifications = Notification.objects.filter(user=request.user).select_related(
            "reservation", "reservation__room"
        )
        unread_count = notifications.filter(read_at__isnull=True).count()
        latest = notifications[:NOTIFICATION_DISPLAY_LIMIT]
        return Response(
            {
                "unread_count": unread_count,
                "poll_interval_seconds": NOTIFICATION_POLL_INTERVAL_SECONDS,
                "notifications": NotificationSerializer(latest, many=True).data,
            }
        )


class MarkNotificationReadView(APIView):
    def post(self, request, notification_id):
        notification = get_object_or_404(
            Notification.objects.filter(user=request.user), pk=notification_id
        )
        if notification.read_at is None:
            Notification.objects.filter(
                pk=notification.pk, user=request.user, read_at__isnull=True
            ).update(read_at=timezone.now())
            notification.refresh_from_db()
        return Response(NotificationSerializer(notification).data)


class AdminReportsView(generics.GenericAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = ReportQuerySerializer

    def get(self, request):
        query = self.get_serializer(data={
            "from_date": request.query_params.get("from"),
            "to_date": request.query_params.get("to"),
        })
        query.is_valid(raise_exception=True)
        from_date = query.validated_data["from_date"]
        to_date = query.validated_data["to_date"]
        window_start = timezone.make_aware(datetime.combine(from_date, time.min))
        window_end = timezone.make_aware(datetime.combine(to_date + timedelta(days=1), time.min))
        violations = (
            Violation.objects.filter(
                reservation__status=Reservation.Status.CANCELLED_EXPIRED,
                reservation__start_time__lt=window_end,
                reservation__start_time__gte=window_start,
            )
            .values("user_id", "user__username")
            .annotate(violation_count=Count("id"))
            .order_by("user__username")
        )
        return Response(
            {
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "room_occupancy": room_occupancy_report(from_date, to_date),
                "violations": [
                    {
                        "user_id": item["user_id"],
                        "username": item["user__username"],
                        "violation_count": item["violation_count"],
                    }
                    for item in violations
                ],
                "operating_hours_per_day": OPERATING_END_HOUR - OPERATING_START_HOUR,
            }
        )
