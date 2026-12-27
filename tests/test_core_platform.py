"""docs/backend/02 — core platform tests."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, connection, models
from django.http import HttpResponse, JsonResponse
from django.test import RequestFactory
from rest_framework.exceptions import NotFound, ValidationError

from audit.services import audit
from core.exceptions import waterway_exception_handler
from core.idempotency import idempotent
from core.middleware import OperatorContextMiddleware, RequestIDMiddleware
from core.models import IdempotencyKey, PublicIdMixin, TenantScopedModel
from core.refs import generate_public_ref
from operators.models import Operator

factory = RequestFactory()


class Widget(TenantScopedModel):
    """Test-only tenant-scoped model; table created per-test via schema_editor."""

    name = models.CharField(max_length=32)

    class Meta:
        app_label = "tests"


class WidgetWithRef(PublicIdMixin):
    PUBLIC_REF_PREFIX = "wgt_"

    class Meta:
        app_label = "tests"


@pytest.fixture
def widget_table(transactional_db):
    # transaction=True: schema_editor commits per-call — create/drop can't
    # share a transaction or Postgres rejects the DROP (pending triggers).
    with connection.schema_editor() as se:
        se.create_model(Widget)
        se.create_model(WidgetWithRef)
    yield
    with connection.schema_editor() as se:
        se.delete_model(WidgetWithRef)
        se.delete_model(Widget)


@pytest.fixture
def operators(transactional_db):
    a = Operator.objects.create(name="Alpha Ferries", slug="alpha")
    b = Operator.objects.create(name="Beta Boats", slug="beta")
    yield a, b
    # Widget is not an installed model, so Django's deletion collector can't
    # cascade — remove referencing rows first if the table exists.
    existing = set(connection.introspection.table_names())
    if Widget._meta.db_table in existing:
        Widget.objects.filter(operator__in=[a, b]).delete()
    if WidgetWithRef._meta.db_table in existing:
        WidgetWithRef.objects.all().delete()
    Operator.objects.filter(pk__in=[a.pk, b.pk]).delete()


# --- public references --------------------------------------------------


def test_public_ref_is_unguessable_and_prefixed():
    r1, r2 = generate_public_ref("bk_"), generate_public_ref("bk_")
    assert r1.startswith("bk_") and r2.startswith("bk_")
    assert r1 != r2
    assert len(r1) == 3 + 20


@pytest.mark.django_db(transaction=True)
def test_mixin_assigns_ref_on_save(widget_table, operators):
    w = WidgetWithRef.objects.create()
    assert w.public_ref.startswith("wgt_")


# --- tenant scoping -----------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_for_operator_isolates_rows(widget_table, operators):
    a, b = operators
    Widget.objects.create(operator=a, name="a1")
    Widget.objects.create(operator=b, name="b1")

    assert [w.name for w in Widget.objects.for_operator(a)] == ["a1"]
    assert [w.name for w in Widget.objects.for_operator(b)] == ["b1"]


@pytest.mark.django_db(transaction=True)
def test_unscoped_all_raises_under_guard(widget_table, operators):
    a, _ = operators
    Widget.objects.create(operator=a, name="x")
    with pytest.raises(ImproperlyConfigured):
        list(Widget.objects.all())
    with pytest.raises(ImproperlyConfigured):
        Widget.objects.count()
    # filtered access still works
    assert Widget.objects.filter(name="x").count() == 1


# --- idempotency --------------------------------------------------------


@pytest.mark.django_db
def test_idempotent_replays_stored_response():
    calls = []

    @idempotent("test.scope")
    def view(request):
        calls.append(1)
        return JsonResponse({"ok": True}, status=201)

    req = factory.post("/x", HTTP_IDEMPOTENCY_KEY="key-1")
    first = view(req)
    second = view(req)

    assert len(calls) == 1
    assert first.status_code == second.status_code == 201
    assert second.content == b'{"ok": true}'


@pytest.mark.django_db
def test_idempotent_without_key_executes_normally():
    calls = []

    @idempotent("test.scope")
    def view(request):
        calls.append(1)
        return JsonResponse({"ok": True})

    view(factory.post("/x"))
    view(factory.post("/x"))
    assert len(calls) == 2


@pytest.mark.django_db
def test_idempotency_key_scope_key_unique():
    IdempotencyKey.objects.create(scope="s", key="k", response_body={})
    with pytest.raises(IntegrityError):
        IdempotencyKey.objects.create(scope="s", key="k", response_body={})


# --- audit ---------------------------------------------------------------


@pytest.mark.django_db
def test_audit_records_object_and_operator(operators):
    op, _ = operators
    event = audit("operator.reviewed", obj=op, outcome="accepted")
    assert event.action == "operator.reviewed"
    assert event.object_type == "operators.operator"
    assert event.object_id == str(op.pk)
    assert event.operator == op
    assert event.metadata == {"outcome": "accepted"}


@pytest.mark.django_db
def test_audit_picks_up_request_context(operators):
    op, _ = operators
    request = factory.post("/x")
    request.request_id = "rid-123"  # type: ignore[attr-defined]
    request.operator = op  # type: ignore[attr-defined]
    request.user = AnonymousUser()
    event = audit("test.action", request=request)
    assert event.request_id == "rid-123"
    assert event.operator == op


# --- exception envelope ---------------------------------------------------


def test_exception_handler_error_shape():
    resp = waterway_exception_handler(NotFound(), {})
    assert resp.status_code == 404
    assert resp.data["error"]["code"] == "not_found"
    assert "Not found" in resp.data["error"]["message"]


def test_exception_handler_validation_error():
    exc = ValidationError({"phone": ["This field is required."]})
    resp = waterway_exception_handler(exc, {})
    assert resp.data["error"]["code"] == "invalid"
    assert resp.data["error"]["message"] == "This field is required."
    assert resp.data["error"]["details"] == {"phone": ["This field is required."]}


# --- middleware -----------------------------------------------------------


def test_request_id_middleware_sets_header():
    response = HttpResponse()
    mw = RequestIDMiddleware(lambda r: response)
    out = mw(factory.get("/x"))
    assert "X-Request-Id" in out


def test_request_id_middleware_echoes_client_id():
    response = HttpResponse()
    mw = RequestIDMiddleware(lambda r: response)
    out = mw(factory.get("/x", HTTP_X_REQUEST_ID="abc-123"))
    assert out["X-Request-Id"] == "abc-123"


@pytest.mark.django_db
def test_operator_context_resolves_header(operators):
    op, _ = operators
    mw = OperatorContextMiddleware(lambda r: r)
    request = factory.get("/x", HTTP_X_OPERATOR_ID=op.slug)
    mw(request)
    assert request.operator == op  # type: ignore[attr-defined]


@pytest.mark.django_db
def test_operator_context_none_without_identifier(operators):
    mw = OperatorContextMiddleware(lambda r: r)
    request = factory.get("/x")
    mw(request)
    assert request.operator is None  # type: ignore[attr-defined]
