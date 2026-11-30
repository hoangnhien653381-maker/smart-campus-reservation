import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("rooms", "0001_initial"),
    ]
    operations = [
        migrations.CreateModel(
            name="Reservation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("start_time", models.DateTimeField()),
                ("end_time", models.DateTimeField()),
                ("status", models.CharField(choices=[("CONFIRMED", "Đã xác nhận"), ("CHECKED_IN", "Đã check-in"), ("CANCELLED_EXPIRED", "Hủy do quá hạn"), ("COMPLETED", "Hoàn thành"), ("CANCELLED", "Đã hủy")], default="CONFIRMED", max_length=20)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("room", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="reservations", to="rooms.room")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="reservations", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-start_time"]},
        ),
        migrations.CreateModel(
            name="QRCheckInToken",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("jti", models.CharField(max_length=32, unique=True)),
                ("expires_at", models.DateTimeField()),
                ("used_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("reservation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="qr_tokens", to="reservations.reservation")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Violation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reason", models.CharField(max_length=255)),
                ("logged_at", models.DateTimeField(auto_now_add=True)),
                ("reservation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="violations", to="reservations.reservation")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="violations", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-logged_at"]},
        ),
        migrations.AddIndex(
            model_name="reservation",
            index=models.Index(fields=["room", "start_time", "end_time"], name="res_room_time_idx"),
        ),
    ]
