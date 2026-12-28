"""Shared fixtures: operator tenants, members, API client, MFA helpers."""

import pytest
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient

from accounts.models import OperatorMembership, User
from operators.models import Operator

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
    """member(role, op=None, email=None) → (user, ACTIVE membership)."""

    def make(role="agent", op=None, email=None):
        op = op or operator
        email = email or f"{role}-{op.slug}-{id(op)}@test.dev"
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


@pytest.fixture
def sudo_owner(api, operator, member):
    """Owner + confirmed TOTP (privileged identities must enrol MFA)."""
    owner, membership = member("owner")
    confirmed_totp(owner)
    login(api, owner.email)
    return owner, membership


def grant_sudo(api, password=PASSWORD):
    resp = api.post("/api/v1/auth/confirm", {"password": password}, format="json")
    assert resp.status_code == 200
