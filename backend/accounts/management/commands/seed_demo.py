from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from rooms.models import HardwareResource, Room


class Command(BaseCommand):
    help = "Tạo hoặc cập nhật tài khoản và phòng demo, an toàn khi chạy lặp lại."

    def handle(self, *args, **options):
        user_model = get_user_model()
        users = [
            {"username": "admin01", "password": "Admin@12345", "is_staff": True, "is_superuser": True},
            {"username": "52200001", "password": "Student@12345", "is_staff": False, "is_superuser": False},
            {"username": "52200002", "password": "Student@12345", "is_staff": False, "is_superuser": False},
            {"username": "52200003", "password": "Student@12345", "is_staff": False, "is_superuser": False},
        ]
        for item in users:
            values = item.copy()
            password = values.pop("password")
            user, created = user_model.objects.get_or_create(
                username=values["username"], defaults=values
            )
            changed = created
            if not user.check_password(password):
                user.set_password(password)
                changed = True
            for field, value in values.items():
                if getattr(user, field) != value:
                    setattr(user, field, value)
                    changed = True
            if changed:
                user.save()

        room_rows = [
            ("Study Room A", 4, Room.Status.AVAILABLE),
            ("Study Room B", 4, Room.Status.AVAILABLE),
            ("Study Room C", 6, Room.Status.AVAILABLE),
            ("Study Room D", 6, Room.Status.AVAILABLE),
            ("Study Room E", 8, Room.Status.AVAILABLE),
            ("Study Room F", 8, Room.Status.AVAILABLE),
            ("Lecture Hall G", 20, Room.Status.MAINTENANCE),
            ("Lecture Hall H", 20, Room.Status.MAINTENANCE),
        ]
        for name, capacity, room_status in room_rows:
            room, _ = Room.objects.update_or_create(
                name=name,
                defaults={"capacity": capacity, "status": room_status},
            )
            resource_rows = [
                ("Projector", "Display", 1, 1, HardwareResource.Status.AVAILABLE),
                ("Whiteboard", "Writing", 1, 1, HardwareResource.Status.AVAILABLE),
                ("HDMI cable", "Cable", 2, 2, HardwareResource.Status.AVAILABLE),
                ("Power outlet", "Power", 4, 4, HardwareResource.Status.AVAILABLE),
            ]
            if room_status == Room.Status.MAINTENANCE:
                resource_rows[0] = (
                    "Projector", "Display", 1, 0, HardwareResource.Status.MAINTENANCE
                )
            for resource_name, category, total, operational, resource_status in resource_rows:
                HardwareResource.objects.get_or_create(
                    room=room,
                    name=resource_name,
                    defaults={
                        "category": category,
                        "total_quantity": total,
                        "operational_quantity": operational,
                        "status": resource_status,
                    },
                )
        self.stdout.write(
            self.style.SUCCESS("Đã tạo/cập nhật 4 tài khoản, 8 phòng và 32 tài nguyên thiết bị demo.")
        )
