"""Payment provider abstraction (10 doc).

``get_provider(code)`` returns an adapter; gateways are configuration
(ReferenceData kind=payment_provider), so adding Paystack/Flutterwave
later is a provider module + a reference-data row — no code reshuffle.

For the pilot only ``cash`` and ``sandbox`` (test double) are concrete;
online gateways raise ``NotImplementedError`` until credentials land.
"""

import hmac
from hashlib import sha256

from django.conf import settings


class PaymentProvider:
    code = "abstract"

    def initiate(self, payment) -> dict:
        """Kick off the charge → provider metadata incl. provider_ref."""
        raise NotImplementedError

    def refund(self, payment, amount_minor: int) -> dict:
        raise NotImplementedError

    def verify_webhook(self, headers: dict, body: bytes) -> bool:
        """Validate the webhook signature."""
        raise NotImplementedError


class CashProvider(PaymentProvider):
    """Counter cash — recording IS the charge; no external call."""

    code = "cash"

    def initiate(self, payment) -> dict:
        return {"provider_ref": f"cash-{payment.public_ref}", "success": True}

    def refund(self, payment, amount_minor: int) -> dict:
        return {"provider_ref": f"cash-refund-{payment.public_ref}", "success": True}

    def verify_webhook(self, headers, body) -> bool:
        return False  # cash never produces webhooks


class SandboxProvider(PaymentProvider):
    """Deterministic test double standing in for hosted gateways."""

    code = "sandbox"

    def initiate(self, payment) -> dict:
        return {
            "provider_ref": f"sb-{payment.public_ref}",
            "success": True,
            "next_action": "sandbox://pay",
        }

    def refund(self, payment, amount_minor: int) -> dict:
        return {"provider_ref": f"sb-rf-{payment.public_ref}", "success": True}

    def verify_webhook(self, headers, body) -> bool:
        secret = getattr(settings, "SANDBOX_WEBHOOK_SECRET", b"test-secret")
        if isinstance(secret, str):
            secret = secret.encode()
        expected = hmac.new(secret, body, sha256).hexdigest()
        return hmac.compare_digest(expected, headers.get("X-Signature", ""))


_PROVIDERS = {p.code: p for p in (CashProvider(), SandboxProvider())}


def get_provider(code: str) -> PaymentProvider:
    try:
        return _PROVIDERS[code]
    except KeyError:
        raise NotImplementedError(f"Payment provider '{code}' is not integrated.") from None
