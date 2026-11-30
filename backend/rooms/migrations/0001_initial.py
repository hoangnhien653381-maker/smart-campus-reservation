from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Room",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120, unique=True)),
                ("capacity", models.PositiveSmallIntegerField()),
                ("status", models.CharField(choices=[("AVAILABLE", "Sẵn sàng"), ("MAINTENANCE", "Bảo trì")], default="AVAILABLE", max_length=16)),
            ],
            options={"ordering": ["name"]},
        ),
    ]
