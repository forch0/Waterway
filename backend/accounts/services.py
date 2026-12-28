"""Sudo (re-authentication) and MFA helpers.

Sensitive operations — escalation contacts, branding, role changes —
require a fresh password confirmation (PRD §11.3): ``grant_sudo`` sets a
short-lived session flag checked by ``RequireSudo``.
"""

import datetime

from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from .models import OperatorMembership, User

SUDO_SESSION_KEY = "sudo_until"
SUDO_TTL_SECONDS = 600


def grant_sudo(request) -> None:
    request.session[SUDO_SESSION_KEY] = (
        timezone.now() + datetime.timedelta(seconds=SUDO_TTL_SECONDS)
    ).isoformat()


def sudo_active(request) -> bool:
    raw = request.session.get(SUDO_SESSION_KEY)
    if not raw:
        return False
    try:
        until = datetime.datetime.fromisoformat(raw)
    except ValueError:
        return False
    if timezone.is_naive(until):
        until = timezone.make_aware(until)
    return timezone.now() < until


def has_confirmed_totp(user: User) -> bool:
    return TOTPDevice.objects.filter(user=user, confirmed=True).exists()


def requires_mfa(user: User) -> bool:
    """Privileged identities must enrol TOTP: platform staff + owners."""
    if user.platform_role is not None:
        return True
    return OperatorMembership.objects.filter(
        user=user,
        role=OperatorMembership.Role.OWNER,
        status=OperatorMembership.Status.ACTIVE,
    ).exists()
