"""Django REST Framework serializers for SampattuPay checkout, orders, and webhooks."""

from rest_framework import serializers

from .models import Order, WebhookDeliveryLog


class CheckoutItemSerializer(serializers.Serializer):
    slug = serializers.CharField(max_length=120)
    quantity = serializers.IntegerField(min_value=1, max_value=20, default=1)


class CreateCheckoutSessionSerializer(serializers.Serializer):
    items = CheckoutItemSerializer(many=True, allow_empty=False)
    customerName = serializers.CharField(max_length=120, required=False, default="Guest Customer")
    customerEmail = serializers.EmailField(max_length=160, required=False, default="customer@example.com")
    customerPhone = serializers.CharField(max_length=32, required=False, allow_blank=True, default="9876543210")
    shippingAddress = serializers.CharField(max_length=300, required=False, allow_blank=True, default="Bengaluru, India")
    includeOrderBump = serializers.BooleanField(required=False, default=False)
    promoCode = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")


class CapturePaymentSerializer(serializers.Serializer):
    referenceCode = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    utr = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    payerName = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    upiApp = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    receiptUrl = serializers.CharField(max_length=400, required=False, allow_blank=True, default="")
    status = serializers.CharField(max_length=40, required=False, allow_blank=True, default="approved")


class OrderSerializer(serializers.ModelSerializer):
    orderId = serializers.CharField(source="order_id")
    customerName = serializers.CharField(source="customer_name")
    customerEmail = serializers.EmailField(source="customer_email")
    customerPhone = serializers.CharField(source="customer_phone")
    shippingAddress = serializers.CharField(source="shipping_address")
    includeOrderBump = serializers.BooleanField(source="include_order_bump")
    promoCode = serializers.CharField(source="promo_code")
    paymentStatus = serializers.CharField(source="payment_status")
    payloomReference = serializers.CharField(source="payloom_reference")
    payerName = serializers.CharField(source="payer_name")
    upiApp = serializers.CharField(source="upi_app")
    receiptUrl = serializers.CharField(source="receipt_url")
    createdAt = serializers.DateTimeField(source="created_at")
    updatedAt = serializers.DateTimeField(source="updated_at")
    totals = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "orderId",
            "customerName",
            "customerEmail",
            "customerPhone",
            "shippingAddress",
            "items",
            "includeOrderBump",
            "promoCode",
            "totals",
            "paymentStatus",
            "payloomReference",
            "utr",
            "payerName",
            "upiApp",
            "receiptUrl",
            "createdAt",
            "updatedAt",
        ]

    def get_totals(self, obj: Order) -> dict[str, float]:
        return {
            "subtotal": float(obj.subtotal),
            "discount": float(obj.discount),
            "shipping": float(obj.shipping),
            "total": float(obj.total),
        }


class WebhookDeliveryLogSerializer(serializers.ModelSerializer):
    eventId = serializers.CharField(source="event_id")
    eventName = serializers.CharField(source="event_name")
    orderId = serializers.CharField(source="order_id")
    signatureValid = serializers.BooleanField(source="signature_valid")
    signatureVersion = serializers.CharField(source="signature_version")
    httpStatus = serializers.IntegerField(source="http_status")
    createdAt = serializers.DateTimeField(source="created_at")

    class Meta:
        model = WebhookDeliveryLog
        fields = [
            "id",
            "eventId",
            "eventName",
            "orderId",
            "signatureValid",
            "signatureVersion",
            "httpStatus",
            "note",
            "createdAt",
        ]
