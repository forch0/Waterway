"""Seed jurisdictional reference data (Nigeria default set).

Uses ORM ``update_or_create`` rather than ``loaddata`` so the command is
idempotent and honour auto timestamps — re-running updates labels/metadata
in place instead of inserting raw fixture rows.
"""

import json
from pathlib import Path

from django.apps import apps
from django.core.management.base import BaseCommand

from core.models import ReferenceData


class Command(BaseCommand):
    help = "Load ReferenceData fixtures for a jurisdiction (default: NG)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--jurisdiction",
            default="NG",
            help="Fixture suffix, e.g. NG -> reference_data_ng.json",
        )

    def handle(self, *args, **options):
        jurisdiction = options["jurisdiction"].lower()
        fixture = (
            Path(apps.get_app_config("core").path)
            / "fixtures"
            / f"reference_data_{jurisdiction}.json"
        )
        rows = json.loads(fixture.read_text(encoding="utf-8"))

        created = updated = 0
        for row in rows:
            fields = row["fields"]
            _, was_created = ReferenceData.objects.update_or_create(
                kind=fields["kind"],
                code=fields["code"],
                jurisdiction=fields.get("jurisdiction", jurisdiction.upper()),
                defaults={
                    "label": fields["label"],
                    "metadata": fields.get("metadata", {}),
                    "is_active": fields.get("is_active", True),
                },
            )
            created += was_created
            updated += not was_created

        self.stdout.write(
            self.style.SUCCESS(f"{fixture.name}: {created} created, {updated} updated")
        )
