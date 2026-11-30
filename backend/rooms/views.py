from datetime import datetime, time, timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from config.constants import OPERATING_END_HOUR, OPERATING_START_HOUR
from reservations.models import Reservation, ReservationResource
from .models import HardwareResource, Room
from .serializers import (
    HardwareResourceManageSerializer,
    HardwareResourceSerializer,
    RoomSearchSerializer,
)


class AvailableRoomsView(generics.GenericAPIView):
    serializer_class = RoomSearchSerializer

    def get(self, request):
        query = self.get_serializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        selected_date = query.validated_data["date"]
        zone = timezone.get_current_timezone()
        current_time = timezone.now()
        day_start = timezone.make_aware(datetime.combine(selected_date, time.min), zone)
        day_end = timezone.make_aware(datetime.combine(selected_date + timedelta(days=1), time.min), zone)
        active = Reservation.objects.filter(
            start_time__lt=day_end,
            end_time__gt=day_start,
            status__in=(Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN),
        )
        results = []
        for room in Room.objects.prefetch_related("hardware_resources").all():
            room_reservations = list(active.filter(room=room).only("start_time", "end_time"))
            resources = list(room.hardware_resources.all())
            allocations = list(
                ReservationResource.objects.filter(
                    resource__room=room,
                    reservation__in=room_reservations,
                ).select_related("reservation")
            )
            slots = []
            slot_starts = []
            for hour in range(OPERATING_START_HOUR, OPERATING_END_HOUR):
                start = timezone.make_aware(datetime.combine(selected_date, time(hour=hour)), zone)
                end = start + timedelta(hours=1)
                slot_starts.append((start, end))
                booked = any(res.start_time < end and res.end_time > start for res in room_reservations)
                if room.status == Room.Status.MAINTENANCE:
                    slot_status = "MAINTENANCE"
                elif booked:
                    slot_status = "BOOKED"
                elif start <= current_time:
                    slot_status = "PAST"
                else:
                    slot_status = "AVAILABLE"
                slots.append(
                    {
                        "start_time": start.isoformat(),
                        "end_time": end.isoformat(),
                        "status": slot_status,
                    }
                )
            resource_data = []
            for resource in resources:
                available_by_slot = []
                for start, end in slot_starts:
                    used = sum(
                        allocation.quantity
                        for allocation in allocations
                        if allocation.resource_id == resource.pk
                        and allocation.reservation.start_time < end
                        and allocation.reservation.end_time > start
                    )
                    capacity = (
                        resource.operational_quantity
                        if resource.status == HardwareResource.Status.AVAILABLE
                        else 0
                    )
                    available_by_slot.append(max(0, capacity - used))
                resource_data.append(
                    {
                        **HardwareResourceSerializer(resource).data,
                        "available_by_slot": available_by_slot,
                    }
                )
            results.append(
                {"id": room.pk, "name": room.name, "capacity": room.capacity,
                 "status": room.status,
                 "resources": resource_data,
                 "slots": slots}
            )
        return Response({"date": selected_date.isoformat(), "rooms": results})


class HardwareResourceQuerySerializer(serializers.Serializer):
    room_id = serializers.IntegerField(min_value=1, required=False)


class HardwareResourceListView(generics.GenericAPIView):
    serializer_class = HardwareResourceQuerySerializer

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated()]
        return [IsAdminUser()]

    def get(self, request, resource_id=None):
        if resource_id is not None:
            resource = get_object_or_404(
                HardwareResource.objects.select_related("room"), pk=resource_id
            )
            return Response(HardwareResourceSerializer(resource).data)
        query = self.get_serializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        resources = HardwareResource.objects.select_related("room").all()
        room_id = query.validated_data.get("room_id")
        if room_id is not None:
            resources = resources.filter(room_id=room_id)
        return Response(HardwareResourceSerializer(resources, many=True).data)

    def post(self, request):
        serializer = HardwareResourceManageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resource = serializer.save()
        return Response(
            HardwareResourceSerializer(resource).data, status=status.HTTP_201_CREATED
        )

    def patch(self, request, resource_id=None):
        with transaction.atomic():
            resource = get_object_or_404(
                HardwareResource.objects.select_for_update(), pk=resource_id
            )
            serializer = HardwareResourceManageSerializer(
                resource, data=request.data, partial=True
            )
            serializer.is_valid(raise_exception=True)
            proposed_status = serializer.validated_data.get("status", resource.status)
            proposed_quantity = serializer.validated_data.get(
                "operational_quantity", resource.operational_quantity
            )
            capacity = (
                0 if proposed_status == HardwareResource.Status.MAINTENANCE
                else proposed_quantity
            )
            allocations = list(
                ReservationResource.objects.filter(
                    resource=resource,
                    reservation__status__in=(
                        Reservation.Status.CONFIRMED,
                        Reservation.Status.CHECKED_IN,
                    ),
                ).values_list(
                    "quantity", "reservation__start_time", "reservation__end_time"
                )
            )
            events = []
            for quantity, start_time, end_time in allocations:
                events.append((start_time, 1, quantity))
                events.append((end_time, 0, -quantity))
            current_quantity = 0
            max_reserved = 0
            for _, _, quantity_delta in sorted(events):
                current_quantity += quantity_delta
                max_reserved = max(max_reserved, current_quantity)
            if max_reserved > capacity:
                raise ValidationError(
                    {
                        "operational_quantity": (
                            "Số lượng hoặc trạng thái mới không thể đáp ứng các lượt đặt thiết bị đang còn hiệu lực."
                        )
                    }
                )
            resource = serializer.save()
        return Response(HardwareResourceSerializer(resource).data)
