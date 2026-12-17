"""Server-authoritative product catalog, order bump, promo codes, and Decimal INR pricing."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

PRODUCTS: list[dict[str, Any]] = [
    {
        "id": "prod-live-test",
        "slug": "sampattupay-live-test-pass",
        "name": "SampattuPay ₹1 Live UPI Test Pass",
        "category": "Developer",
        "price": 1.00,
        "mrp": 10.00,
        "rating": 5.0,
        "badge": "₹1 Live Test",
        "accent": "linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%)",
        "icon": "⚡",
        "isDigital": True,
        "description": "Test Django 4.2 + DRF checkout APIs, payment.js modal, and raw-body HMAC-SHA256 webhooks live for ₹1.",
    },
    {
        "id": "prod-keyboard",
        "slug": "aero-75-keyboard",
        "name": "Aero 75% Aluminum Mechanical Keyboard",
        "category": "Workspace",
        "price": 3499.00,
        "mrp": 4999.00,
        "rating": 4.9,
        "badge": "Bestseller",
        "accent": "linear-gradient(135deg, #0f172a 0%, #334155 100%)",
        "icon": "⌨️",
        "isDigital": False,
        "description": "Tri-mode wireless gasket-mount mechanical keyboard with hot-swappable tactile switches and 4000mAh battery.",
    },
    {
        "id": "prod-anc",
        "slug": "pulse-anc-headphones",
        "name": "Pulse Studio Adaptive ANC Headphones",
        "category": "Audio",
        "price": 2799.00,
        "mrp": 3999.00,
        "rating": 4.8,
        "badge": "30% OFF",
        "accent": "linear-gradient(135deg, #1e1b4b 0%, #4338ca 100%)",
        "icon": "🎧",
        "isDigital": False,
        "description": "45dB hybrid active noise cancellation, 40mm titanium drivers, and 48-hour USB-C battery life.",
    },
    {
        "id": "prod-watch",
        "slug": "chrono-amoled-watch",
        "name": "Chrono Ultra AMOLED Smart Watch",
        "category": "Wearables",
        "price": 2499.00,
        "mrp": 3699.00,
        "rating": 4.7,
        "badge": "New",
        "accent": "linear-gradient(135deg, #064e3b 0%, #059669 100%)",
        "icon": "⌚",
        "isDigital": False,
        "description": "1.43-inch 60Hz always-on AMOLED sapphire display with dual-band GPS and 5 ATM water resistance.",
    },
    {
        "id": "prod-gan",
        "slug": "nova-65w-gan-charger",
        "name": "Nova 65W 3-Port GaN Fast Charger",
        "category": "Power",
        "price": 1499.00,
        "mrp": 2199.00,
        "rating": 4.9,
        "badge": "Top Rated",
        "accent": "linear-gradient(135deg, #7c2d12 0%, #ea580c 100%)",
        "icon": "🔌",
        "isDigital": False,
        "description": "Pocket-sized 65W Gallium Nitride PD 3.0 charger for laptops, tablets, and smartphones.",
    },
    {
        "id": "prod-lamp",
        "slug": "lumina-desk-lamp",
        "name": "Lumina CRI 95+ Architect Desk Lamp",
        "category": "Workspace",
        "price": 1699.00,
        "mrp": 2499.00,
        "rating": 4.8,
        "badge": "Studio Pick",
        "accent": "linear-gradient(135deg, #3b0764 0%, #9333ea 100%)",
        "icon": "💡",
        "isDigital": False,
        "description": "Flicker-free asymmetric studio desk bar with 5 color temperatures and integrated USB-C output.",
    },
]

CHECKOUT_ORDER_BUMP: dict[str, Any] = {
    "id": "priority-shield",
    "title": "Priority Express Dispatch + 1-Year Accidental Shield",
    "subtitle": "Same-day insured shipping with instant 1-tap replacement protection",
    "price": 99.00,
    "originalPrice": 249.00,
    "badge": "60% OFF",
}

PROMO_CODES: list[dict[str, Any]] = [
    {"code": "PAYLOOM10", "type": "percent", "value": 10, "minOrder": 500, "label": "10% off orders ₹500+"},
    {"code": "WELCOME200", "type": "flat", "value": 200, "minOrder": 1000, "label": "₹200 off orders ₹1,000+"},
    {"code": "FREESHIP", "type": "freeship", "value": 0, "minOrder": 1, "label": "Free express shipping"},
]

PRODUCTS_BY_SLUG: dict[str, dict[str, Any]] = {p["slug"]: p for p in PRODUCTS}


def _d(value: float | int | str | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_totals(
    items: list[dict[str, Any]],
    include_order_bump: bool = False,
    promo_code: str = "",
    free_shipping_threshold: Decimal = Decimal("999.00"),
    standard_shipping_fee: Decimal = Decimal("49.00"),
) -> dict[str, Decimal]:
    if not items:
        zero = Decimal("0.00")
        return {
            "items_subtotal": zero,
            "bump_subtotal": zero,
            "subtotal": zero,
            "discount": zero,
            "shipping": zero,
            "total": zero,
        }

    items_subtotal = sum((_d(i["price"]) * int(i["quantity"]) for i in items), Decimal("0.00"))
    items_subtotal = _d(items_subtotal)
    bump_subtotal = _d(CHECKOUT_ORDER_BUMP["price"]) if include_order_bump else Decimal("0.00")
    subtotal = _d(items_subtotal + bump_subtotal)

    is_digital_only = (
        not include_order_bump
        and all(
            bool(i.get("isDigital") or i.get("slug") == "sampattupay-live-test-pass")
            for i in items
        )
    )

    clean_code = (promo_code or "").strip().upper()
    promo = next((p for p in PROMO_CODES if p["code"] == clean_code), None)

    discount = Decimal("0.00")
    free_ship_by_promo = False
    if promo and subtotal >= _d(promo["minOrder"]):
        if promo["type"] == "percent":
            discount = _d((subtotal * Decimal(str(promo["value"]))) / Decimal("100"))
        elif promo["type"] == "flat":
            discount = _d(min(subtotal, _d(promo["value"])))
        elif promo["type"] == "freeship":
            free_ship_by_promo = True

    after_discount = max(Decimal("0.00"), _d(subtotal - discount))
    shipping = (
        Decimal("0.00")
        if (is_digital_only or free_ship_by_promo or after_discount >= free_shipping_threshold)
        else _d(standard_shipping_fee)
    )
    total = _d(max(Decimal("1.00"), after_discount + shipping))

    return {
        "items_subtotal": items_subtotal,
        "bump_subtotal": bump_subtotal,
        "subtotal": subtotal,
        "discount": discount,
        "shipping": shipping,
        "total": total,
    }
