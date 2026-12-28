"""docs/backend/06 — vessels, documents, defects, crew + credentials."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from crew.models import CrewCredential, CrewMember
from terminals.models import Terminal
from tests.conftest import confirmed_totp, login
from vessels.models import Vessel


@pytest.fixture
def vessel(operator):
    return Vessel.objects.create(
        operator=operator, name="MV Adija", capacity=60, vessel_type="ferry"
    )


def as_role(api, member, role):
    user, _ = member(role, email=f"{role}-fleet@test.dev")
    if role == "owner":
        confirmed_totp(user)
    login(api, user.email)


# --- vessels ---------------------------------------------------------------


@pytest.mark.django_db
def test_vessel_crud_and_dispatchable_flag(api, operator, member, vessel):
    as_role(api, member, "dispatcher")
    url = f"/api/v1/operators/{operator.id}/vessels"

    resp = api.post(
        url,
        {"name": "MV Bee", "capacity": 40, "vessel_type": "boat"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["public_ref"].startswith("vs_")
    assert resp.data["is_dispatchable"] is True


@pytest.mark.django_db
def test_agent_can_read_not_write_vessels(api, operator, member):
    as_role(api, member, "agent")
    url = f"/api/v1/operators/{operator.id}/vessels"
    assert api.get(url).status_code == 200
    assert api.post(url, {"name": "X", "capacity": 10}, format="json").status_code == 403


@pytest.mark.django_db
def test_foreign_home_terminal_rejected(api, operator, other_operator, member):
    as_role(api, member, "dispatcher")
    foreign = Terminal.objects.create(operator=other_operator, name="F")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/vessels",
        {"name": "MV X", "capacity": 20, "home_terminal": str(foreign.id)},
        format="json",
    )
    assert resp.status_code == 400


# --- defects + dispatchability ---------------------------------------------


@pytest.mark.django_db
def test_crew_reports_defect_critical_blocks_dispatch(api, operator, member, vessel):
    as_role(api, member, "crew")
    url = f"/api/v1/operators/{operator.id}/vessels/{vessel.id}/defects"

    resp = api.post(
        url,
        {"description": "Hull crack below waterline", "severity": "critical"},
        format="json",
    )
    assert resp.status_code == 201

    vessel.refresh_from_db()
    assert vessel.is_dispatchable is False

    # resolve → dispatchable again (by dispatcher)
    as_role(api, member, "dispatcher")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/defects/{resp.data['id']}/resolve",
        {"resolution_notes": "Patch welded, inspected"},
        format="json",
    )
    assert resp.status_code == 200
    vessel.refresh_from_db()
    assert vessel.is_dispatchable is True


# --- vessel documents --------------------------------------------------------


@pytest.mark.django_db
def test_vessel_document_review_flow(api, operator, member, vessel):
    as_role(api, member, "dispatcher")
    doc = SimpleUploadedFile("reg.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/vessels/{vessel.id}/documents",
        {"document_type": "vessel_registration", "file": doc},
        format="multipart",
    )
    assert resp.status_code == 201
    doc_id = resp.data["id"]

    resp = api.post(
        f"/api/v1/operators/{operator.id}/vessel-documents/{doc_id}/review",
        {"outcome": "verified"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["status"] == "verified"


# --- crew -------------------------------------------------------------------


@pytest.mark.django_db
def test_crew_crud_and_credentials(api, operator, member):
    as_role(api, member, "dispatcher")
    url = f"/api/v1/operators/{operator.id}/crew"

    resp = api.post(
        url,
        {"full_name": "Capt. Adaeze O.", "phone": "+234801", "crew_role": "captain"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["public_ref"].startswith("cr_")
    crew_id = resp.data["id"]

    resp = api.post(
        f"/api/v1/operators/{operator.id}/crew/{crew_id}/credentials",
        {"credential_type": "captain_licence", "reference_number": "LIC-99"},
        format="json",
    )
    assert resp.status_code == 201
    cred_id = resp.data["id"]
    assert resp.data["status"] == "pending"

    resp = api.post(
        f"/api/v1/operators/{operator.id}/crew-credentials/{cred_id}/review",
        {"outcome": "verified"},
        format="json",
    )
    assert resp.status_code == 200
    assert CrewCredential.objects.get(pk=cred_id).status == "verified"


@pytest.mark.django_db
def test_crew_user_link_requires_membership(api, operator, other_operator, member):
    """Linking a crew record to a user from another operator is rejected."""
    as_role(api, member, "dispatcher")
    outsider, _ = member("crew", op=other_operator, email="beta-crew@test.dev")

    resp = api.post(
        f"/api/v1/operators/{operator.id}/crew",
        {
            "full_name": "Bad Link",
            "phone": "1",
            "crew_role": "deckhand",
            "user": str(outsider.id),
        },
        format="json",
    )
    assert resp.status_code == 400
    assert not CrewMember.objects.filter(phone="1").exists()
