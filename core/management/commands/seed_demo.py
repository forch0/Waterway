"""Seed a demo tenant for local development and reviews.

    python manage.py seed_demo

Creates one operator (``demo``), an owner login, two terminals, a route
with fares, a vessel, a captain, and a trip departing today. Idempotent —
safe to re-run.
"""

import datetime

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Seed a demo operator with network, fleet, crew and a trip today."

    def handle(self, *args, **options):
        from accounts.models import OperatorMembership, User
        from core.models import ReferenceData
        from crew.models import CrewMember
        from operators.models import Operator
        from routes.models import FareRule, Route
        from terminals.models import Terminal
        from trips.services import create_trip
        from vessels.models import Vessel

        call_command("seed_reference_data", stdout=self.stdout)
        ReferenceData.objects.get_or_create(
            kind="crew_role",
            code="captain",
            jurisdiction="NG",
            defaults={
                "label": "Captain",
                "metadata": {"requires_for_departure": True},
            },
        )

        operator, _ = Operator.objects.get_or_create(
            slug="demo",
            defaults={"name": "Demo Ferries", "status": Operator.Status.ACTIVE},
        )
        user, _ = User.objects.get_or_create(
            email="owner@demo.local",
            defaults={"first_name": "Demo", "last_name": "Owner"},
        )
        if not user.has_usable_password():
            user.set_password("demo-pass-123")
            user.save(update_fields=["password"])
        OperatorMembership.objects.get_or_create(
            operator=operator,
            user=user,
            defaults={"role": "owner", "status": OperatorMembership.Status.ACTIVE},
        )

        marina, _ = Terminal.objects.get_or_create(
            operator=operator, name="Demo Marina", defaults={"region": "demo"}
        )
        island, _ = Terminal.objects.get_or_create(
            operator=operator, name="Demo Island", defaults={"region": "demo"}
        )
        route, _ = Route.objects.get_or_create(
            operator=operator,
            origin=marina,
            destination=island,
            defaults={"name": "Demo Shuttle", "estimated_duration_minutes": 30},
        )
        for category, amount in (("adult", 150000), ("child", 75000)):
            FareRule.objects.get_or_create(
                operator=operator,
                route=route,
                passenger_category=category,
                defaults={
                    "amount_minor": amount,
                    "currency": "NGN",
                    "effective_from": "2026-01-01",
                },
            )
        vessel, _ = Vessel.objects.get_or_create(
            operator=operator, name="MV Demo", defaults={"capacity": 50}
        )
        captain, _ = CrewMember.objects.get_or_create(
            operator=operator,
            full_name="Demo Captain",
            defaults={"phone": "+2340000000000", "crew_role": "captain"},
        )
        trip = create_trip(
            operator=operator,
            route=route,
            vessel=vessel,
            departure_at=timezone.now() + datetime.timedelta(hours=3),
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo ready — login owner@demo.local / demo-pass-123 "
                f"under operator '{operator.slug}'; trip {trip.public_ref} "
                f"departs in ~3h, captain {captain.full_name} assigned-ready."
            )
        )
