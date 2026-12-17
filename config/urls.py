"""URL routing for SampattuPay Django 4.2 + DRF Starter Kit."""

from django.contrib import admin
from django.urls import path

from store import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.StorefrontView.as_view(), name="storefront"),
    # DRF REST API endpoints
    path("api/products/", views.ProductCatalogView.as_view(), name="api-products"),
    path(
        "api/checkout/sessions/",
        views.CheckoutSessionCreateView.as_view(),
        name="api-checkout-create",
    ),
    path("api/orders/", views.OrderListAndLogsView.as_view(), name="api-orders"),
    path(
        "api/orders/<str:order_id>/status/",
        views.OrderStatusView.as_view(),
        name="api-order-status",
    ),
    path(
        "api/orders/<str:order_id>/capture/",
        views.CaptureBrowserPaymentView.as_view(),
        name="api-order-capture",
    ),
    path(
        "api/orders/<str:order_id>/simulate-webhook/",
        views.SimulateSignedWebhookView.as_view(),
        name="api-order-simulate-webhook",
    ),
    # Raw-body CSRF-exempt HMAC-SHA256 webhook endpoints
    path(
        "webhooks/sampattupay/",
        views.sampattupay_webhook_view,
        name="webhook-sampattupay",
    ),
    path(
        "webhooks/payloom/",
        views.sampattupay_webhook_view,
        name="webhook-payloom-alias",
    ),
]
