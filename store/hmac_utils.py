"""Timing-safe HMAC-SHA256 webhook signing and verification for SampattuPay."""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class SignatureVerificationResult:
    valid: bool
    version: str
    reason: str


def sign_webhook_payload(
    raw_body: bytes | str,
    secret: str,
    timestamp: int | None = None,
) -> dict[str, str]:
    body_bytes = raw_body.encode("utf-8") if isinstance(raw_body, str) else raw_body
    secret_bytes = secret.encode("utf-8")
    ts = str(timestamp if timestamp is not None else int(time.time()))

    sig_v1 = hmac.new(secret_bytes, body_bytes, hashlib.sha256).hexdigest()
    sig_v2 = hmac.new(
        secret_bytes, f"{ts}.".encode("utf-8") + body_bytes, hashlib.sha256
    ).hexdigest()

    return {
        "timestamp": ts,
        "signature_v1": sig_v1,
        "signature_v2": sig_v2,
    }


def verify_webhook_signature(
    raw_body: bytes | str,
    secret: str,
    signature_v2: str = "",
    timestamp: str = "",
    signature_v1: str = "",
    tolerance_seconds: int = 300,
    now_seconds: int | None = None,
) -> SignatureVerificationResult:
    if not secret:
        return SignatureVerificationResult(
            valid=False,
            version="none",
            reason="SAMPATTUPAY_WEBHOOK_SECRET is not configured.",
        )

    body_bytes = raw_body.encode("utf-8") if isinstance(raw_body, str) else raw_body
    secret_bytes = secret.encode("utf-8")
    now = now_seconds if now_seconds is not None else int(time.time())

    clean_v2 = (signature_v2 or "").strip().lower()
    clean_ts = (timestamp or "").strip()
    clean_v1 = (signature_v1 or "").strip().lower()

    if clean_v2 and clean_ts:
        if not clean_ts.isdigit():
            return SignatureVerificationResult(
                valid=False,
                version="v2",
                reason="Invalid X-PayLoom-Timestamp header.",
            )
        ts_int = int(clean_ts)
        if abs(now - ts_int) > tolerance_seconds:
            return SignatureVerificationResult(
                valid=False,
                version="v2",
                reason="Webhook timestamp is outside the allowed replay window.",
            )
        expected_v2 = hmac.new(
            secret_bytes, f"{clean_ts}.".encode("utf-8") + body_bytes, hashlib.sha256
        ).hexdigest()
        if hmac.compare_digest(expected_v2, clean_v2):
            return SignatureVerificationResult(
                valid=True,
                version="v2",
                reason="Verified via X-PayLoom-Signature-V2.",
            )
        return SignatureVerificationResult(
            valid=False,
            version="v2",
            reason="X-PayLoom-Signature-V2 mismatch.",
        )

    if clean_v1:
        expected_v1 = hmac.new(secret_bytes, body_bytes, hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected_v1, clean_v1):
            return SignatureVerificationResult(
                valid=True,
                version="v1",
                reason="Verified via X-PayLoom-Signature (V1 fallback).",
            )
        return SignatureVerificationResult(
            valid=False,
            version="v1",
            reason="X-PayLoom-Signature mismatch.",
        )

    return SignatureVerificationResult(
        valid=False,
        version="none",
        reason="Missing X-PayLoom-Signature-V2 / X-PayLoom-Signature headers.",
    )
