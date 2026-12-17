"""Django Admin registrations for Orders and Webhook audit logs."""

from django.contrib import admin

from .models import Order, ProcessedWebhookEvent, WebhookDeliveryLog


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_id",
        "customer_name",
        "total",
        "payment_status",
        "utr",
        "payloom_reference",
        "created_at",
    )
    list_filter = ("payment_status", "include_order_bump", "created_at")
    search_fields = ("order_id", "customer_name", "customer_email", "utr", "payloom_reference")
    readonly_fields = ("order_id", "created_at", "updated_at")


@admin.register(ProcessedWebhookEvent)
class ProcessedWebhookEventAdmin(admin.ModelAdmin):
    list_display = ("event_id", "event_name", "processed_at")
    search_fields = ("event_id", "event_name")
    readonly_fields = ("event_id", "event_name", "processed_at")


@admin.register(WebhookDeliveryLog)
class WebhookDeliveryLogAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "event_name",
        "order_id",
        "signature_valid",
        "signature_version",
        "http_status",
        "note",
    )
    list_filter = ("signature_valid", "signature_version", "http_status")
    search_fields = ("event_id", "order_id", "note")
    readonly_fields = (
        "event_id",
        "event_name",
        "order_id",
        "signature_valid",
        "signature_version",
        "http_status",
        "note",
        "created_at",
    )
