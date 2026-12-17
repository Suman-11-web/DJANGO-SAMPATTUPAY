"""DRF API views, storefront renderer, and raw-body HMAC-SHA256 webhook receiver."""

from __future__ import annotations

import hashlib
import json
import random
import secrets
from datetime import datetime, timezone

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpRequest, JsonResponse
from django.shortcuts import render
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .catalog import (
    CHECKOUT_ORDER_BUMP,
    PRODUCTS,
    PRODUCTS_BY_SLUG,
    PROMO_CODES,
    calculate_totals,
)
from .hmac_utils import sign_webhook_payload, verify_webhook_signature
from .models import Order, ProcessedWebhookEvent, WebhookDeliveryLog
from .serializers import (
    CapturePaymentSerializer,
    CreateCheckoutSessionSerializer,
    OrderSerializer,
    WebhookDeliveryLogSerializer,
)


def _is_live_key_configured() -> bool:
    key = getattr(settings, "SAMPATTUPAY_API_KEY", "") or ""
    return bool(key) and "replace_with_your_gateway_key" not in key


def _generate_order_id() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"ORD-{date_part}-{secrets.token_hex(3).upper()}"


class StorefrontView(View):
    def get(self, request: HttpRequest):
        orders = Order.objects.all()[:30]
        logs = WebhookDeliveryLog.objects.all()[:50]
        boot_payload = {
            "storeName": settings.SAMPATTUPAY_STORE_NAME,
            "isLiveKey": _is_live_key_configured(),
            "products": PRODUCTS,
            "promoCodes": PROMO_CODES,
            "orderBump": CHECKOUT_ORDER_BUMP,
            "orders": OrderSerializer(orders, many=True).data,
            "webhookLogs": WebhookDeliveryLogSerializer(logs, many=True).data,
        }
        return render(
            request,
            "store/index.html",
            {
                "store_name": settings.SAMPATTUPAY_STORE_NAME,
                "is_live_key": _is_live_key_configured(),
                "boot_json": json.dumps(boot_payload),
            },
        )


class ProductCatalogView(APIView):
    def get(self, request: Request) -> Response:
        return Response(
            {
                "ok": True,
                "products": PRODUCTS,
                "promoCodes": PROMO_CODES,
                "orderBump": CHECKOUT_ORDER_BUMP,
            }
        )


class CheckoutSessionCreateView(APIView):
    def post(self, request: Request) -> Response:
        serializer = CreateCheckoutSessionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"ok": False, "error": "Invalid checkout payload.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        resolved_items = []
        for item in data["items"]:
            product = PRODUCTS_BY_SLUG.get(item["slug"])
            if not product:
                return Response(
                    {"ok": False, "error": f"Unknown product: {item['slug']}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            resolved_items.append(
                {
                    "slug": product["slug"],
                    "name": product["name"],
                    "price": product["price"],
                    "quantity": int(item["quantity"]),
                    "isDigital": bool(product["isDigital"]),
                }
            )

        include_bump = bool(data.get("includeOrderBump", False))
        promo_code = str(data.get("promoCode", "")).strip().upper()
        totals = calculate_totals(
            resolved_items,
            include_order_bump=include_bump,
            promo_code=promo_code,
        )

        order = Order.objects.create(
            order_id=_generate_order_id(),
            customer_name=data["customerName"].strip(),
            customer_email=data["customerEmail"].strip(),
            customer_phone=data.get("customerPhone", "").strip(),
            shipping_address=data.get("shippingAddress", "").strip(),
            items=[
                {
                    "slug": i["slug"],
                    "name": i["name"],
                    "price": i["price"],
                    "quantity": i["quantity"],
                }
                for i in resolved_items
            ],
            include_order_bump=include_bump,
            promo_code=promo_code,
            subtotal=totals["subtotal"],
            discount=totals["discount"],
            shipping=totals["shipping"],
            total=totals["total"],
            payment_status=Order.PaymentStatus.PENDING,
        )

        return Response(
            {
                "ok": True,
                "order": OrderSerializer(order).data,
                "modalConfig": {
                    "apiKey": settings.SAMPATTUPAY_API_KEY,
                    "sdkUrl": settings.SAMPATTUPAY_SDK_URL,
                    "amount": float(order.total),
                    "title": f"{settings.SAMPATTUPAY_STORE_NAME} · {order.order_id}",
                    "orderId": order.order_id,
                    "customerName": order.customer_name,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class OrderStatusView(APIView):
    def get(self, request: Request, order_id: str) -> Response:
        order = Order.objects.filter(order_id=order_id).first()
        if not order:
            return Response(
                {"ok": False, "error": "Order not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        resp = Response(
            {
                "ok": True,
                "orderId": order.order_id,
                "paymentStatus": order.payment_status,
                "total": float(order.total),
                "payloomReference": order.payloom_reference,
                "utr": order.utr,
                "upiApp": order.upi_app,
                "updatedAt": order.updated_at.isoformat(),
            }
        )
        resp["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return resp


class CaptureBrowserPaymentView(APIView):
    def post(self, request: Request, order_id: str) -> Response:
        order = Order.objects.filter(order_id=order_id).first()
        if not order:
            return Response(
                {"ok": False, "error": "Order not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = CapturePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        st_low = str(d.get("status", "")).lower()
        if order.payment_status == Order.PaymentStatus.PAID or st_low in ("approved", "paid"):
            order.payment_status = Order.PaymentStatus.PAID
        else:
            order.payment_status = Order.PaymentStatus.UNDER_REVIEW

        if d.get("referenceCode"):
            order.payloom_reference = d["referenceCode"]
        if d.get("utr"):
            order.utr = d["utr"]
        if d.get("payerName"):
            order.payer_name = d["payerName"]
        if d.get("upiApp"):
            order.upi_app = d["upiApp"]
        if d.get("receiptUrl"):
            order.receipt_url = d["receiptUrl"]
        order.save()

        return Response({"ok": True, "order": OrderSerializer(order).data})


class OrderListAndLogsView(APIView):
    def get(self, request: Request) -> Response:
        orders = Order.objects.all()[:30]
        logs = WebhookDeliveryLog.objects.all()[:50]
        return Response(
            {
                "ok": True,
                "orders": OrderSerializer(orders, many=True).data,
                "webhookLogs": WebhookDeliveryLogSerializer(logs, many=True).data,
            }
        )


class SimulateSignedWebhookView(APIView):
    def post(self, request: Request, order_id: str) -> Response:
        order = Order.objects.filter(order_id=order_id).first()
        if not order:
            return Response(
                {"ok": False, "error": "Order not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        secret = settings.SAMPATTUPAY_WEBHOOK_SECRET or "whsec_local_django_sandbox_secret"
        event_id = f"evt_sim_{secrets.token_hex(5)}"
        utr = f"4352{random.randint(10000000, 99999999)}"
        ref = f"PLM-DJ-{order.order_id[-6:]}"

        raw_body = json.dumps(
            {
                "event_id": event_id,
                "event": "payment.approved",
                "order_id": order.order_id,
                "reference_code": ref,
                "utr": utr,
                "payer_name": order.customer_name,
                "upi_app": "PhonePe (HMAC-V2 Simulated)",
            }
        ).encode("utf-8")

        signed = sign_webhook_payload(raw_body, secret)
        check = verify_webhook_signature(
            raw_body,
            secret=secret,
            signature_v2=signed["signature_v2"],
            timestamp=signed["timestamp"],
            signature_v1=signed["signature_v1"],
            tolerance_seconds=settings.SAMPATTUPAY_WEBHOOK_TOLERANCE,
        )
        if not check.valid:
            return Response({"ok": False, "error": check.reason}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            ProcessedWebhookEvent.objects.get_or_create(
                event_id=event_id, defaults={"event_name": "payment.approved"}
            )
            order.payment_status = Order.PaymentStatus.PAID
            order.payloom_reference = ref
            order.utr = utr
            order.payer_name = order.customer_name
            order.upi_app = "PhonePe (HMAC-V2 Simulated)"
            order.save()

            log = WebhookDeliveryLog.objects.create(
                event_id=event_id,
                event_name="payment.approved",
                order_id=order.order_id,
                signature_valid=True,
                signature_version=check.version,
                http_status=200,
                note=f"Order {order.order_id} marked PAID via Django HMAC-V2 simulation",
            )

        return Response(
            {
                "ok": True,
                "order": OrderSerializer(order).data,
                "log": WebhookDeliveryLogSerializer(log).data,
            }
        )


@csrf_exempt
def sampattupay_webhook_view(request: HttpRequest) -> JsonResponse:
    """
    Raw-body CSRF-exempt webhook receiver.
    Reads `request.body` directly before JSON decoding so HMAC-SHA256 matches byte-for-byte.
    """
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "Method not allowed."}, status=405)

    raw_body: bytes = request.body or b""
    sig_v2 = request.headers.get("X-PayLoom-Signature-V2", "")
    sig_v1 = request.headers.get("X-PayLoom-Signature", "")
    timestamp = request.headers.get("X-PayLoom-Timestamp", "")
    header_event = request.headers.get("X-PayLoom-Event", "")
    header_event_id = request.headers.get("X-PayLoom-Event-Id", "")

    check = verify_webhook_signature(
        raw_body=raw_body,
        secret=settings.SAMPATTUPAY_WEBHOOK_SECRET,
        signature_v2=sig_v2,
        timestamp=timestamp,
        signature_v1=sig_v1,
        tolerance_seconds=settings.SAMPATTUPAY_WEBHOOK_TOLERANCE,
    )

    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        if not isinstance(payload, dict):
            payload = {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        payload = {}

    nested = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    event_name = str(payload.get("event") or header_event or "unknown")
    event_id = str(
        payload.get("event_id")
        or header_event_id
        or f"evt_{hashlib.sha256(raw_body).hexdigest()[:12]}"
    )
    order_id = str(payload.get("order_id") or nested.get("order_id") or "unknown")

    if not check.valid:
        WebhookDeliveryLog.objects.create(
            event_id=event_id,
            event_name=event_name,
            order_id=order_id,
            signature_valid=False,
            signature_version=check.version,
            http_status=401,
            note=check.reason,
        )
        return JsonResponse({"ok": False, "error": check.reason}, status=401)

    # Database-backed atomic idempotency check
    try:
        with transaction.atomic():
            ProcessedWebhookEvent.objects.create(event_id=event_id, event_name=event_name)
    except IntegrityError:
        WebhookDeliveryLog.objects.create(
            event_id=event_id,
            event_name=event_name,
            order_id=order_id,
            signature_valid=True,
            signature_version=check.version,
            http_status=200,
            note="Duplicate event_id ignored idempotently.",
        )
        return JsonResponse({"ok": True, "duplicate": True, "eventId": event_id}, status=200)

    order = Order.objects.filter(order_id=order_id).first() if order_id != "unknown" else None
    note = "Verified webhook received (no matching local order)."

    if order is not None:
        ev_lower = event_name.lower()
        if ev_lower in ("payment.approved", "payment.paid", "payment.succeeded"):
            order.payment_status = Order.PaymentStatus.PAID
            order.payloom_reference = str(
                payload.get("reference_code") or nested.get("reference_code") or order.payloom_reference
            )
            order.utr = str(payload.get("utr") or nested.get("utr") or order.utr)
            order.payer_name = str(
                payload.get("payer_name") or nested.get("payer_name") or order.payer_name
            )
            order.upi_app = str(
                payload.get("upi_app") or nested.get("upi_app") or order.upi_app
            )
            order.save()
            note = f"Order {order_id} marked PAID (UTR {order.utr})."
        elif ev_lower in ("payment.failed", "payment.expired", "payment.rejected"):
            if order.payment_status != Order.PaymentStatus.PAID:
                order.payment_status = Order.PaymentStatus.FAILED
                order.save()
            note = f"Order {order_id} marked FAILED ({event_name})."

    WebhookDeliveryLog.objects.create(
        event_id=event_id,
        event_name=event_name,
        order_id=order_id,
        signature_valid=True,
        signature_version=check.version,
        http_status=200,
        note=note,
    )

    return JsonResponse(
        {
            "ok": True,
            "eventId": event_id,
            "orderId": order_id,
            "signatureVersion": check.version,
            "note": note,
        },
        status=200,
    )
