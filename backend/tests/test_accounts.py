"""docs/backend/03 — accounts & RBAC tests.

Covers: session auth flow, TOTP enrolment + enforcement, sudo re-auth,
operator role matrix, cross-tenant denial, invitation accept, terminal
assignment scoping.
"""

import datetime

import pytest
from django.utils import timezone
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient

from accounts.models import (
    OperatorMembership,
    PlatformUser,
    StaffInvitation,
    TerminalAssignment,
    User,
)
from operators.models import Operator
from terminals.models import Terminal

PASSWORD = "sup3r-secret!"


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def operator(db):
    return Operator.objects.create(
        name="Alpha Ferries", slug="alpha", status=Operator.Status.ACTIVE
    )


@pytest.fixture
def other_operator(db):
    return Operator.objects.create(name="Beta Boats", slug="beta", status=Operator.Status.ACTIVE)


@pytest.fixture
def member(db, operator):
    """Factory: member(role, operator, email) → (user, membership)."""

    def make(role="agent", op=None, email=None):
        op = op or operator
        email = email or f"{role}-{op.slug}@test.dev"
        user = User.objects.create_user(email=email, password=PASSWORD)
        membership = OperatorMembership.objects.create(
            operator=op,
            user=user,
            role=role,
            status=OperatorMembership.Status.ACTIVE,
        )
        return user, membership

    return make


def confirmed_totp(user):
    return TOTPDevice.objects.create(user=user, name="default", confirmed=True)


def login(api, email, password=PASSWORD):
    assert api.login(username=email, password=password)


# --- auth flow ------------------------------------------------------------


@pytest.mark.django_db
def test_login_success_returns_me(api, operator, member):
    user, _ = member("agent")
    resp = api.post(
        "/api/v1/auth/login",
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["user"]["email"] == user.email
    assert resp.data["memberships"][0]["operator_slug"] == "alpha"


@pytest.mark.django_db
def test_login_wrong_password_rejected(api, member):
    user, _ = member("agent")
    resp = api.post(
        "/api/v1/auth/login",
        {"email": user.email, "password": "nope"},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_logout_clears_session(api, member):
    user, _ = member("agent")
    login(api, user.email)
    assert api.post("/api/v1/auth/logout").status_code == 204
    assert api.get("/api/v1/auth/me").status_code == 403


# --- MFA -------------------------------------------------------------------


@pytest.mark.django_db
def test_login_requires_otp_when_totp_enrolled(api, member):
    user, _ = member("agent")
    device = confirmed_totp(user)

    resp = api.post(
        "/api/v1/auth/login",
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert resp.status_code == 401
    assert resp.data["error"]["code"] == "mfa_required"

    token = f"{totp(device.bin_key):06d}"
    resp = api.post(
        "/api/v1/auth/login",
        {"email": user.email, "password": PASSWORD, "otp": token},
        format="json",
    )
    assert resp.status_code == 200


@pytest.mark.django_db
def test_owner_blocked_until_mfa_enrolled(api, operator, member):
    user, _ = member("owner")
    login(api, user.email)

    resp = api.get(f"/api/v1/operators/{operator.id}/memberships")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "mfa_enrollment_required"

    # enrol → verify → access granted
    assert api.post("/api/v1/auth/mfa/enroll").status_code == 200
    device = TOTPDevice.objects.get(user=user)
    token = f"{totp(device.bin_key):06d}"
    assert api.post("/api/v1/auth/mfa/verify", {"token": token}).status_code == 200
    assert api.get(f"/api/v1/operators/{operator.id}/memberships").status_code == 200


@pytest.mark.django_db
def test_mfa_enroll_verify_roundtrip(api, member):
    user, _ = member("dispatcher")
    login(api, user.email)

    resp = api.post("/api/v1/auth/mfa/enroll")
    assert resp.status_code == 200
    assert resp.data["provisioning_uri"].startswith("otpauth://")

    device = TOTPDevice.objects.get(user=user)
    token = f"{totp(device.bin_key):06d}"
    assert api.post("/api/v1/auth/mfa/verify", {"token": token}).status_code == 200
    device.refresh_from_db()
    assert device.confirmed


# --- role matrix / cross-tenant -------------------------------------------


@pytest.mark.django_db
def test_memberships_list_owner_only(api, operator, member):
    dispatcher, _ = member("dispatcher")
    login(api, dispatcher.email)
    resp = api.get(f"/api/v1/operators/{operator.id}/memberships")
    assert resp.status_code == 403

    owner, _ = member("owner", email="owner@test.dev")
    confirmed_totp(owner)
    login(api, owner.email)
    resp = api.get(f"/api/v1/operators/{operator.id}/memberships")
    assert resp.status_code == 200


@pytest.mark.django_db
def test_cross_tenant_access_denied(api, operator, other_operator, member):
    """A's owner gets 403 on B's membership surface — no IDOR."""
    owner, _ = member("owner", op=operator, email="a-owner@test.dev")
    confirmed_totp(owner)
    login(api, owner.email)

    resp = api.get(f"/api/v1/operators/{other_operator.id}/memberships")
    assert resp.status_code == 403


@pytest.mark.django_db
def test_platform_staff_passes_operator_gate(api, operator):
    """Ops-admin crosses tenancy for support/verification duties."""
    staff = User.objects.create_user(email="ops@waterway.dev", password=PASSWORD)
    PlatformUser.objects.create(user=staff, role=PlatformUser.Role.OPS_ADMIN)
    confirmed_totp(staff)
    login(api, staff.email)

    resp = api.get(f"/api/v1/operators/{operator.id}/memberships")
    assert resp.status_code == 200


# --- invitations ------------------------------------------------------------


@pytest.mark.django_db
def test_invitation_create_and_accept(api, operator, member):
    owner, _ = member("owner")
    confirmed_totp(owner)
    login(api, owner.email)

    resp = api.post(
        f"/api/v1/operators/{operator.id}/memberships",
        {"email": "newcrew@test.dev", "role": "crew"},
        format="json",
    )
    assert resp.status_code == 201
    token = resp.data["public_ref"]
    assert token.startswith("inv_")

    api.logout()
    resp = api.post(
        f"/api/v1/invitations/{token}/accept",
        {"password": "newpass123", "first_name": "Kunle"},
        format="json",
    )
    assert resp.status_code == 201

    membership = OperatorMembership.objects.get(operator=operator, user__email="newcrew@test.dev")
    assert membership.role == "crew"
    assert membership.status == OperatorMembership.Status.ACTIVE

    assert api.login(username="newcrew@test.dev", password="newpass123")


@pytest.mark.django_db
def test_invitation_expired_rejected(api, operator, member):
    invitation = StaffInvitation.objects.create(
        operator=operator,
        email="late@test.dev",
        role="agent",
        invited_by=member("owner")[0],
        expires_at=timezone.now() - datetime.timedelta(hours=1),
    )
    resp = api.post(
        f"/api/v1/invitations/{invitation.public_ref}/accept",
        {"password": "whatever123"},
        format="json",
    )
    assert resp.status_code == 410


# --- sudo re-auth ------------------------------------------------------------


@pytest.mark.django_db
def test_role_change_requires_sudo(api, operator, member):
    owner, _ = member("owner")
    confirmed_totp(owner)
    _, target = member("agent", email="agent1@test.dev")
    login(api, owner.email)

    url = f"/api/v1/operators/{operator.id}/memberships/{target.id}"
    resp = api.patch(url, {"role": "dispatcher"}, format="json")
    assert resp.status_code == 403

    # wrong password does not grant sudo
    assert api.post("/api/v1/auth/confirm", {"password": "bad"}, format="json").status_code == 403
    assert api.patch(url, {"role": "dispatcher"}, format="json").status_code == 403

    # correct password grants a sudo window
    resp = api.post("/api/v1/auth/confirm", {"password": PASSWORD}, format="json")
    assert resp.status_code == 200
    resp = api.patch(url, {"role": "dispatcher"}, format="json")
    assert resp.status_code == 200
    target.refresh_from_db()
    assert target.role == "dispatcher"


# --- terminal assignment -----------------------------------------------------


@pytest.mark.django_db
def test_terminal_assignment_scoped_to_operator(api, operator, other_operator, member):
    owner, _ = member("owner")
    confirmed_totp(owner)
    _, target = member("crew", email="crew1@test.dev")
    login(api, owner.email)

    own = Terminal.objects.create(operator=operator, name="CMS Jetty")
    foreign = Terminal.objects.create(operator=other_operator, name="Ikorodu")

    base = f"/api/v1/operators/{operator.id}/memberships/{target.id}/assignments"
    resp = api.post(base, {"terminal": str(foreign.id)}, format="json")
    assert resp.status_code == 403
    assert resp.data["error"]["code"] == "cross_tenant"

    resp = api.post(base, {"terminal": str(own.id)}, format="json")
    assert resp.status_code == 201
    assert TerminalAssignment.objects.filter(membership=target, terminal=own).exists()
