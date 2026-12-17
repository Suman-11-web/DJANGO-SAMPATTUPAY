"""Comprehensive Django TestCase suite for checkout API, pricing math, and HMAC webhooks."""

import json
from decimal import Decimal

from django.test import TestCase, override_settings

from .catalog import calculate_totals
from .hmac_utils import sign_webhook_payload, verify_webhook_signature
from .models import Order, ProcessedWebhookEvent, WebhookDeliveryLog


class HmacAndPricingTests(TestCase):
    def test_v2_hmac_verification_and_replay_rejection(self) -> None:
        secret = "whsec_django_unit_test"
        raw = b'{"event_id":"evt_1","event":"payment.approved","order_id":"ORD-1"}'
        now = 1766000000
        signed = sign_webhook_payload(raw, secret, timestamp=now)

        ok = verify_webhook_signature(
            raw,
            secret=secret,
            signature_v2=signed["signature_v2"],
            timestamp=signed["timestamp"],
            tolerance_seconds=300,
            now_seconds=now + 15,
        )
        self.assertTrue(ok.valid)
        self.assertEqual(ok.version, "v2")

        tampered = verify_webhook_signature(
            b'{"event_id":"evt_1","amount":9999}',
            secret=secret,
            signature_v2=signed["signature_v2"],
            timestamp=signed["timestamp"],
            tolerance_seconds=300,
            now_seconds=now + 15,
        )
        self.assertFalse(tampered.valid)

        stale = verify_webhook_signature(
            raw,
            secret=secret,
            signature_v2=signed["signature_v2"],
            timestamp=signed["timestamp"],
            tolerance_seconds=300,
            now_seconds=now + 601,
        )
        self.assertFalse(stale.valid)

    def test_v1_hmac_fallback(self) -> None:
        secret = "whsec_django_unit_test"
        raw = b'{"event":"payment.approved","order_id":"ORD-V1"}'
        signed = sign_webhook_payload(raw, secret)
        res = verify_webhook_signature(raw, secret=secret, signature_v1=signed["signature_v1"])
        self.assertTrue(res.valid)
        self.assertEqual(res.version, "v1")

    def test_decimal_totals_for_digital_pass_and_promo(self) -> None:
        digital = calculate_totals(
            [{"slug": "sampattupay-live-test-pass", "price": 1.0, "quantity": 1, "isDigital": True}]
        )
        self.assertEqual(digital["shipping"], Decimal("0.00"))
        self.assertEqual(digital["total"], Decimal("1.00"))

        physical = calculate_totals(
            [{"slug": "nova-65w-gan-charger", "price": 1499.0, "quantity": 1, "isDigital": False}],
            include_order_bump=True,
            promo_code="PAYLOOM10",
        )
        self.assertEqual(physical["subtotal"], Decimal("1598.00"))
        self.assertEqual(physical["discount"], Decimal("159.80"))
        self.assertEqual(physical["total"], Decimal("1438.20"))


@override_settings(SAMPATTUPAY_WEBHOOK_SECRET="whsec_django_integration_secret")
class CheckoutAndWebhookFlowTests(TestCase):
    def test_full_checkout_webhook_idempotency_and_polling_flow(self) -> None:
        # 1. Create order via DRF endpoint
        create_resp = self.client.post(
            "/api/checkout/sessions/",
            data=json.dumps(
                {
                    "items": [{"slug": "sampattupay-live-test-pass", "quantity": 1}],
                    "customerName": "Aarav Sharma",
                    "customerEmail": "aarav@example.com",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(create_resp.status_code, 201)
        order_id = create_resp.json()["order"]["orderId"]
        self.assertEqual(create_resp.json()["order"]["totals"]["total"], 1.0)

        # 2. Reject forged webhook signature
        bad_resp = self.client.post(
            "/webhooks/sampattupay/",
            data=b'{"event":"payment.approved","order_id":"' + order_id.encode() + b'"}',
            content_type="application/json",
            HTTP_X_PAYLOOM_SIGNATURE="deadbeef",
        )
        self.assertEqual(bad_resp.status_code, 401)

        # 3. Accept valid signed V2 webhook and mark PAID
        raw_payload = json.dumps(
            {
                "event_id": "evt_live_001",
                "event": "payment.approved",
                "order_id": order_id,
                "reference_code": "PLM-TEST-99",
                "utr": "435288889999",
                "upi_app": "PhonePe",
            }
        ).encode("utf-8")
        signed = sign_webhook_payload(raw_payload, "whsec_django_integration_secret")

        ok_resp = self.client.post(
            "/webhooks/sampattupay/",
            data=raw_payload,
            content_type="application/json",
            HTTP_X_PAYLOOM_SIGNATURE_V2=signed["signature_v2"],
            HTTP_X_PAYLOOM_TIMESTAMP=signed["timestamp"],
            HTTP_X_PAYLOOM_EVENT="payment.approved",
            HTTP_X_PAYLOOM_EVENT_ID="evt_live_001",
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(ok_resp.json()["signatureVersion"], "v2")

        # 4. Duplicate event_id is safely ignored idempotently
        dup_resp = self.client.post(
            "/webhooks/sampattupay/",
            data=raw_payload,
            content_type="application/json",
            HTTP_X_PAYLOOM_SIGNATURE_V2=signed["signature_v2"],
            HTTP_X_PAYLOOM_TIMESTAMP=signed["timestamp"],
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertTrue(dup_resp.json().get("duplicate"))
        self.assertEqual(ProcessedWebhookEvent.objects.count(), 1)
        self.assertEqual(WebhookDeliveryLog.objects.count(), 3)

        # 5. Live polling endpoint reflects PAID + UTR
        poll_resp = self.client.get(f"/api/orders/{order_id}/status/")
        self.assertEqual(poll_resp.status_code, 200)
        self.assertEqual(poll_resp.json()["paymentStatus"], "PAID")
        self.assertEqual(poll_resp.json()["utr"], "435288889999")
        self.assertEqual(Order.objects.get(order_id=order_id).payment_status, Order.PaymentStatus.PAID)
