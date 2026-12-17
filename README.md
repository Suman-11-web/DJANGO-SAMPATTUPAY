# SampattuPay Django 4.2 + DRF Starter Kit

Official **Python / Django 4.2 + Django REST Framework (DRF)** full-stack e-commerce starter kit for **SampattuPay** (Zero-Fee UPI Payment Gateway).

## Features Included

- **Django REST Framework APIs (`store/views.py`, `store/serializers.py`)**: Server-authoritative `Decimal` pricing, Order Bump & promo code validation (`PAYLOOM10`, `WELCOME200`, `FREESHIP`), and typed `CheckoutSession` creation.
- **Raw-Body CSRF-Exempt HMAC-SHA256 Webhook Receiver (`POST /webhooks/sampattupay/` & `/webhooks/payloom/`)**: Reads exact `request.body` bytes before JSON decoding, verifies `X-PayLoom-Signature-V2` + `X-PayLoom-Timestamp` replay window (with `X-PayLoom-Signature` V1 fallback) via `hmac.compare_digest()`.
- **Database-Backed Idempotency (`ProcessedWebhookEvent`)**: Atomic `transaction.atomic()` deduplication prevents double fulfillment on webhook retries.
- **Django Admin & Audit Logs (`/admin/`)**: Manage `Order`, `ProcessedWebhookEvent`, and `WebhookDeliveryLog` records directly in Django Admin.
- **Responsive Storefront & Live Webhook Inspector (`/`)**: ₹1 Live UPI Test Pass, `payment.js` modal integration, `no-store` live status polling, printable Verified Receipts, and built-in **Simulate Signed V2 Webhook** sandbox tool.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver 8000
```

Open port `8000` in your browser. To access `/admin/`, create a superuser:

```bash
python manage.py createsuperuser
```

## Run Tests

```bash
python manage.py test
```

## Environment Variables

| Variable | Description |
| --- | --- |
| `DJANGO_SECRET_KEY` | Django cryptographic secret key |
| `DJANGO_DEBUG` | `True` for local dev, `False` for production |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames |
| `SAMPATTUPAY_API_KEY` | Your SampattuPay Merchant Public Gateway Key (`pk_live_...` or `pk_test_...`) |
| `SAMPATTUPAY_WEBHOOK_SECRET` | Webhook signing secret from SampattuPay Merchant Dashboard → Webhooks |
| `SAMPATTUPAY_SDK_URL` | Drop-in `payment.js` SDK URL |
| `SAMPATTUPAY_WEBHOOK_TOLERANCE` | Replay-window tolerance in seconds (default `300`) |
| `SAMPATTUPAY_STORE_NAME` | Storefront display name |

## Webhook Configuration

In SampattuPay Merchant Dashboard → **Webhooks**, append either route to your deployed origin:

```text
/webhooks/sampattupay/
```

Compatibility alias:

```text
/webhooks/payloom/
```
