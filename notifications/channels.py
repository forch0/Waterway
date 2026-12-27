"""Delivery channel registry — same pattern as payments.providers.

Real providers (SMS aggregators, SMTP/ESP) plug in behind this
interface; the channel a deployment uses is config, not code (FR-16).
"""

from django.conf import settings


class BaseChannel:
    name = "base"

    def send(self, notification) -> dict:
        """Returns {"ok": bool, "detail": str}."""
        raise NotImplementedError


class LogChannel(BaseChannel):
    """Dev/sandbox — records success without touching a network."""

    name = "log"

    def send(self, notification) -> dict:
        return {"ok": True, "detail": "logged"}


class FailChannel(BaseChannel):
    """Test-only channel that always fails — exercises fallback."""

    name = "fail"

    def send(self, notification) -> dict:
        return {"ok": False, "detail": "simulated carrier rejection (e.g. DND)"}


class FailSmsChannel(BaseChannel):
    """Test-only — SMS rejected (carrier DND), email delivers."""

    name = "fail_sms"

    def send(self, notification) -> dict:
        if notification.channel == "sms":
            return {"ok": False, "detail": "simulated DND filtering"}
        return {"ok": True, "detail": "delivered via fallback"}


_CHANNELS = {
    "log": LogChannel(),
    "fail": FailChannel(),
    "fail_sms": FailSmsChannel(),
}


def get_channel(name: str) -> BaseChannel:
    try:
        return _CHANNELS[name]
    except KeyError:
        raise NotImplementedError(f"Notification channel '{name}' is not integrated.") from None


def active_channel() -> str:
    """Deployment-configured delivery backend — env, not code."""
    return getattr(settings, "NOTIFICATION_CHANNEL", "log")
