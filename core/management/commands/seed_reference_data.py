"""Load jurisdictional reference data (Nigeria default set)."""

from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Load ReferenceData fixtures for a jurisdiction (default: NG)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--jurisdiction",
            default="NG",
            help="Fixture suffix, e.g. NG -> reference_data_ng.json",
        )

    def handle(self, *args, **options):
        fixture = f"reference_data_{options['jurisdiction'].lower()}.json"
        call_command("loaddata", fixture, app_label="core")
        self.stdout.write(self.style.SUCCESS(f"Loaded {fixture}"))
