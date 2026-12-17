"""Django ORM models for SampattuPay Orders, idempotent webhook events, and delivery logs."""

from django.db import models


class Order(models.Model):
    class PaymentStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"

    order_id = models.CharField(max_length=64, unique=True, db_index=True)
    customer_name = models.CharField(max_length=120)
    customer_email = models.EmailField(max_length=160)
    customer_phone = models.CharField(max_length=32, blank=True, default="")
    shipping_address = models.CharField(max_length=300, blank=True, default="")
    items = models.JSONField(default=list)
    include_order_bump = models.BooleanField(default=False)
    promo_code = models.CharField(max_length=40, blank=True, default="")

    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        db_index=True,
    )
    payloom_reference = models.CharField(max_length=120, blank=True, default="")
    utr = models.CharField(max_length=80, blank=True, default="", db_index=True)
    payer_name = models.CharField(max_length=120, blank=True, default="")
    upi_app = models.CharField(max_length=80, blank=True, default="")
    receipt_url = models.URLField(max_length=400, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.order_id} · ₹{self.total} ({self.payment_status})"


class ProcessedWebhookEvent(models.Model):
    """Database-backed idempotency table preventing duplicate webhook processing."""

    event_id = models.CharField(max_length=128, unique=True, db_index=True)
    event_name = models.CharField(max_length=80, blank=True, default="")
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-processed_at"]

    def __str__(self) -> str:
        return f"{self.event_id} ({self.event_name})"


class WebhookDeliveryLog(models.Model):
    """Audit log of incoming SampattuPay webhook deliveries for the live inspector."""

    event_id = models.CharField(max_length=128, blank=True, default="")
    event_name = models.CharField(max_length=80, blank=True, default="")
    order_id = models.CharField(max_length=64, blank=True, default="")
    signature_valid = models.BooleanField(default=False)
    signature_version = models.CharField(max_length=16, blank=True, default="none")
    http_status = models.PositiveSmallIntegerField(default=200)
    note = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.event_name} [{self.http_status}] {self.order_id}"
