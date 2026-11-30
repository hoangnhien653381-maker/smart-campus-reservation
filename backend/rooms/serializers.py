from rest_framework import serializers

from .models import HardwareResource, Room

class RoomSearchSerializer(serializers.Serializer):
    date = serializers.DateField()


class HardwareResourceSerializer(serializers.ModelSerializer):
    room_id = serializers.IntegerField(read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)

    class Meta:
        model = HardwareResource
        fields = (
            "id", "room_id", "room_name", "name", "category", "total_quantity",
            "operational_quantity", "status", "notes", "updated_at",
        )


class HardwareResourceManageSerializer(serializers.ModelSerializer):
    room_id = serializers.PrimaryKeyRelatedField(source="room", queryset=Room.objects.all())

    class Meta:
        model = HardwareResource
        fields = (
            "id", "room_id", "name", "category", "total_quantity",
            "operational_quantity", "status", "notes",
        )
        read_only_fields = ("id",)

    def validate(self, attrs):
        if (
            self.instance
            and "room" in attrs
            and attrs["room"].pk != self.instance.room_id
            and self.instance.allocations.filter(
                reservation__status__in=("CONFIRMED", "CHECKED_IN")
            ).exists()
        ):
            raise serializers.ValidationError(
                {"room_id": "Không thể chuyển thiết bị khi vẫn còn lượt đặt đang sử dụng thiết bị này."}
            )
        total = attrs.get("total_quantity", getattr(self.instance, "total_quantity", 0))
        operational = attrs.get(
            "operational_quantity", getattr(self.instance, "operational_quantity", 0)
        )
        if operational > total:
            raise serializers.ValidationError(
                {"operational_quantity": "Số thiết bị hoạt động không thể vượt tổng số lượng."}
            )
        return attrs
