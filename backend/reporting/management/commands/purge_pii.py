"""Anonymise passenger PII past the retention window (PRD §11.2).

Data minimisation: manifests and bookings don't need names/phones
forever — after ``--days`` (default 365) on finished trips we blank the
PII but keep the operational record (counts, refs, audit).

    python manage.py purge_pii --days 365 [--dry-run] [--operator <id>]
"""

import datetime

from django.core.management.base import BaseCommand
from django.utils import timezone

from bookings.models import PassengerRecord
from trips.models import Trip

PII_FIELDS = ("full_name", "phone", "emergency_contact_name", "emergency_contact_phone")
REDACTED = "[purged]"


class Command(BaseCommand):
    help = "Anonymise passenger PII older than the retention window."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=365)
        parser.add_argument("--operator", type=str, default=None)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        cutoff = timezone.now() - datetime.timedelta(days=options["days"])
        finished = (Trip.Status.CLOSED, Trip.Status.CANCELLED, Trip.Status.ARRIVED)
        qs = PassengerRecord.objects.filter(
            booking__trip__status__in=finished,
            booking__trip__departure_at__lt=cutoff,
        ).exclude(full_name=REDACTED)
        if options["operator"]:
            qs = qs.filter(operator_id=options["operator"])

        count = qs.count()
        if options["dry_run"]:
            self.stdout.write(f"[dry-run] would purge {count} passenger records")
            return
        qs.update(
            full_name=REDACTED,
            phone="",
            emergency_contact_name="",
            emergency_contact_phone="",
        )
        self.stdout.write(self.style.SUCCESS(f"purged PII from {count} passenger records"))
