"""docs/backend/04 — operator config: profile, documents, branding,
settings, escalation contacts, platform onboarding + status transitions."""

import pytest

from accounts.models import PlatformUser, User
from audit.models import AuditEvent
from operators.models import (
    EscalationContact,
    Operator,
    OperatorBranding,
    OperatorDocument,
    OperatorSetting,
)
from tests.conftest import PASSWORD, confirmed_totp, grant_sudo, login


@pytest.fixture
def platform_admin(db):
    staff = User.objects.create_user(email="ops@waterway.dev", password=PASSWORD)
    PlatformUser.objects.create(user=staff, role=PlatformUser.Role.OPS_ADMIN)
    confirmed_totp(staff)
    return staff


# --- platform onboarding ---------------------------------------------------


@pytest.mark.django_db
def test_platform_creates_and_activates_operator(api, platform_admin):
    login(api, platform_admin.email)

    resp = api.post(
        "/api/v1/operators",
        {"name": "Delta Marine", "slug": "delta", "contact_email": "d@m.ng"},
        format="json",
    )
    assert resp.status_code == 201
    op_id = resp.data["id"]
    assert resp.data["status"] == "onboarding"

    resp = api.post(f"/api/v1/operators/{op_id}/status", {"status": "active"}, format="json")
    assert resp.status_code == 200
    assert resp.data["status"] == "active"


@pytest.mark.django_db
def test_invalid_status_transition_rejected(api, platform_admin):
    op = Operator.objects.create(name="X", slug="x")  # onboarding
    login(api, platform_admin.email)

    # suspended → suspended is not in ALLOWED_TRANSITIONS from onboarding
    resp = api.post(
        f"/api/v1/operators/{op.id}/status",
        {"status": "suspended"},
        format="json",
    )
    assert resp.status_code == 200  # onboarding → suspended allowed

    resp = api.post(
        f"/api/v1/operators/{op.id}/status",
        {"status": "onboarding"},
        format="json",
    )
    assert resp.status_code == 409


@pytest.mark.django_db
def test_operator_surface_denied_to_non_members(api, operator, member):
    agent, _ = member("agent", email="nobody@test.dev")
    agent.memberships.all().delete()  # strip membership
    login(api, agent.email)
    assert api.get(f"/api/v1/operators/{operator.id}").status_code == 403


# --- profile ---------------------------------------------------------------


@pytest.mark.django_db
def test_owner_reads_and_patches_profile(api, operator, member):
    owner, _ = member("owner")
    confirmed_totp(owner)
    login(api, owner.email)

    resp = api.get(f"/api/v1/operators/{operator.id}")
    assert resp.status_code == 200
    assert resp.data["slug"] == "alpha"

    resp = api.patch(
        f"/api/v1/operators/{operator.id}",
        {"contact_phone": "+2348000000000"},
        format="json",
    )
    assert resp.status_code == 200
    operator.refresh_from_db()
    assert operator.contact_phone == "+2348000000000"

    # status cannot be mutated through the profile endpoint
    resp = api.patch(
        f"/api/v1/operators/{operator.id}",
        {"status": "suspended"},
        format="json",
    )
    operator.refresh_from_db()
    assert operator.status == "active"


# --- document register -----------------------------------------------------


@pytest.mark.django_db
def test_document_upload_and_platform_review(api, operator, member, platform_admin):
    from django.core.files.uploadedfile import SimpleUploadedFile

    owner, _ = member("owner")
    confirmed_totp(owner)
    login(api, owner.email)

    licence = SimpleUploadedFile("licence.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/documents",
        {"document_type": "operator_licence", "file": licence},
        format="multipart",
    )
    assert resp.status_code == 201
    doc_id = resp.data["id"]
    assert resp.data["status"] == "pending"

    login(api, platform_admin.email)
    resp = api.post(
        f"/api/v1/operators/{operator.id}/documents/{doc_id}/review",
        {"outcome": "verified"},
        format="json",
    )
    assert resp.status_code == 200
    doc = OperatorDocument.objects.get(pk=doc_id)
    assert doc.status == "verified"
    assert doc.reviewed_by == platform_admin


# --- branding (sudo-gated) -------------------------------------------------


@pytest.mark.django_db
def test_branding_get_free_patch_requires_sudo(api, operator, sudo_owner):
    url = f"/api/v1/operators/{operator.id}/branding"

    assert api.get(url).status_code == 200  # auto-created

    resp = api.patch(url, {"primary_color": "#1A7F5A"}, format="json")
    assert resp.status_code == 403

    grant_sudo(api)
    resp = api.patch(
        url,
        {"primary_color": "#1A7F5A", "display_name": "Alpha Ferries"},
        format="json",
    )
    assert resp.status_code == 200
    branding = OperatorBranding.objects.get(operator=operator)
    assert branding.primary_color == "#1A7F5A"
    assert AuditEvent.objects.filter(action="operator.branding_updated").exists()


@pytest.mark.django_db
def test_branding_rejects_bad_hex(api, operator, sudo_owner):
    grant_sudo(api)
    resp = api.patch(
        f"/api/v1/operators/{operator.id}/branding",
        {"primary_color": "green"},
        format="json",
    )
    assert resp.status_code == 400


# --- settings ---------------------------------------------------------------


@pytest.mark.django_db
def test_settings_bulk_upsert(api, operator, sudo_owner):
    url = f"/api/v1/operators/{operator.id}/settings"
    resp = api.put(
        url,
        {
            "settings": [
                {"key": "booking_cutoff_minutes", "value": {"minutes": 30}},
                {"key": "locale", "value": {"language": "en"}},
            ]
        },
        format="json",
    )
    assert resp.status_code == 200
    assert OperatorSetting.objects.for_operator(operator).count() == 2

    # idempotent re-put updates rather than duplicates
    api.put(url, {"settings": [{"key": "locale", "value": {"language": "yo"}}]}, format="json")
    assert OperatorSetting.objects.for_operator(operator).count() == 2
    assert OperatorSetting.objects.get(operator=operator, key="locale").value["language"] == "yo"


# --- escalation contacts (sudo-gated mutations) -----------------------------


@pytest.mark.django_db
def test_escalation_contacts_require_sudo_to_mutate(api, operator, sudo_owner):
    url = f"/api/v1/operators/{operator.id}/escalation-contacts"

    resp = api.get(url)
    assert resp.status_code == 200

    resp = api.post(url, {"name": "Cmdr. Bello", "phone": "+2341"}, format="json")
    assert resp.status_code == 403

    grant_sudo(api)
    resp = api.post(url, {"name": "Cmdr. Bello", "phone": "+2341"}, format="json")
    assert resp.status_code == 201
    contact_id = resp.data["id"]

    assert api.delete(f"{url}/{contact_id}").status_code == 204
    assert not EscalationContact.objects.filter(pk=contact_id).exists()


@pytest.mark.django_db
def test_escalation_contact_cross_tenant_404(api, operator, other_operator, sudo_owner):
    foreign = EscalationContact.objects.create(operator=other_operator, name="X", phone="1")
    grant_sudo(api)
    url = f"/api/v1/operators/{operator.id}/escalation-contacts/{foreign.id}"
    assert api.patch(url, {"name": "y"}, format="json").status_code == 404
