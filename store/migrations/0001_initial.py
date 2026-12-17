# Generated initial migration for SampattuPay Django 4.2 + DRF Starter Kit

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Order",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("order_id", models.CharField(db_index=True, max_length=64, unique=True)),
                ("customer_name", models.CharField(max_length=120)),
                ("customer_email", models.EmailField(max_length=160)),
                ("customer_phone", models.CharField(blank=True, default="", max_length=32)),
                ("shipping_address", models.CharField(blank=True, default="", max_length=300)),
                ("items", models.JSONField(default=list)),
                ("include_order_bump", models.BooleanField(default=False)),
                ("promo_code", models.CharField(blank=True, default="", max_length=40)),
                ("subtotal", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("discount", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("shipping", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("total", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                (
                    "payment_status",
                    models.CharField(
                        choices=[
                            ("PENDING", "Pending"),
                            ("UNDER_REVIEW", "Under Review"),
                            ("PAID", "Paid"),
                            ("FAILED", "Failed"),
                        ],
                        db_index=True,
                        default="PENDING",
                        max_length=20,
                    ),
                ),
                ("payloom_reference", models.CharField(blank=True, default="", max_length=120)),
                ("utr", models.CharField(blank=True, db_index=True, default="", max_length=80)),
                ("payer_name", models.CharField(blank=True, default="", max_length=120)),
                ("upi_app", models.CharField(blank=True, default="", max_length=80)),
                ("receipt_url", models.URLField(blank=True, default="", max_length=400)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="ProcessedWebhookEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_id", models.CharField(db_index=True, max_length=128, unique=True)),
                ("event_name", models.CharField(blank=True, default="", max_length=80)),
                ("processed_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-processed_at"]},
        ),
        migrations.CreateModel(
            name="WebhookDeliveryLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_id", models.CharField(blank=True, default="", max_length=128)),
                ("event_name", models.CharField(blank=True, default="", max_length=80)),
                ("order_id", models.CharField(blank=True, default="", max_length=64)),
                ("signature_valid", models.BooleanField(default=False)),
                ("signature_version", models.CharField(blank=True, default="none", max_length=16)),
                ("http_status", models.PositiveSmallIntegerField(default=200)),
                ("note", models.CharField(blank=True, default="", max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
