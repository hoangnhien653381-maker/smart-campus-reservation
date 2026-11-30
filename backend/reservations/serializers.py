from rest_framework import serializers

from .models import Notification, Reservation


class ReservationResourceRequestSerializer(serializers.Serializer):
    resource_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Mỗi thiết bị phải là một đối tượng.")
        extra_fields = set(data) - set(self.fields)
        if extra_fields:
            raise serializers.ValidationError("Mỗi thiết bị chỉ nhận resource_id và quantity.")
        return super().to_internal_value(data)


class ReservationCreateSerializer(serializers.Serializer):
    room_id = serializers.IntegerField(min_value=1)
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
    resources = ReservationResourceRequestSerializer(many=True, required=False, default=list)


class ReservationSerializer(serializers.ModelSerializer):
    room_id = serializers.IntegerField(read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)
    resources = serializers.SerializerMethodField()

    class Meta:
        model = Reservation
        fields = (
            "id", "room_id", "room_name", "start_time", "end_time", "status",
            "created_at", "resources",
        )

    def get_resources(self, reservation):
        return [
            {
                "resource_id": allocation.resource_id,
                "name": allocation.resource.name,
                "quantity": allocation.quantity,
            }
            for allocation in reservation.reserved_resources.select_related("resource").all()
        ]


class CheckInSerializer(serializers.Serializer):
    token = serializers.CharField(trim_whitespace=True)


class ReportQuerySerializer(serializers.Serializer):
    from_date = serializers.DateField()
    to_date = serializers.DateField()

    def validate(self, attrs):
        if attrs["to_date"] < attrs["from_date"]:
            raise serializers.ValidationError("Ngày kết thúc phải bằng hoặc sau ngày bắt đầu.")
        return attrs


class NotificationSerializer(serializers.ModelSerializer):
    reservation_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Notification
        fields = ("id", "reservation_id", "kind", "title", "message", "created_at", "read_at")
