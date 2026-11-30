from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("reservations", "0002_notification"),
        ("rooms", "0002_hardwareresource"),
    ]

    operations = [
        migrations.CreateModel(
            name="ReservationResource",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("quantity", models.PositiveSmallIntegerField()),
                (
                    "reservation",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="reserved_resources",
                        to="reservations.reservation",
                    ),
                ),
                (
                    "resource",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="allocations",
                        to="rooms.hardwareresource",
                    ),
                ),
            ],
        ),
        migrations.AddConstraint(
            model_name="reservationresource",
            constraint=models.UniqueConstraint(
                fields=("reservation", "resource"), name="reservation_resource_uniq"
            ),
        ),
        migrations.AddConstraint(
            model_name="reservationresource",
            constraint=models.CheckConstraint(
                condition=models.Q(("quantity__gt", 0)),
                name="reservation_resource_qty_positive",
            ),
        ),
    ]
