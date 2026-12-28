"""Seed a rich, realistic demo dataset for local development and demos.

    python manage.py seed_demo

Creates two operators — **Lagoonline Ferries** (active, fully populated
showcase tenant) and **Delta Coast Marine** (mid-onboarding) — spanning
the entire domain: staff across every role, terminals/routes/fares,
schedules materialised into trips, vessels and crew, safety checklists,
a full trip timeline (closed → arrived → overdue → boarding → scheduled
→ cancelled), counter + online bookings, cash sessions, payments,
refunds, manifests, boarding scans, check-ins, an overdue alert,
incidents, notices, notifications, sync devices and audit entries.

Live-path records (bookings, payments, scans, transitions, overdue
detection) go through the real service layer so every invariant holds;
historical rows are written directly to look like real operational
history. Re-running is safe — every create is keyed idempotent.
"""

import datetime
import uuid

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db.models import F
from django.utils import timezone

DEMO_PASSWORD = "demo-pass-123"
DAY = datetime.timedelta(days=1)
HOUR = datetime.timedelta(hours=1)


def _pdf(name):
    return ContentFile(b"%PDF-1.4\n% Waterway demo document\n", name=name)


class Command(BaseCommand):
    help = "Seed a rich demo dataset (two tenants, full operational timeline)."

    def handle(self, *args, **options):
        from django_otp.plugins.otp_totp.models import TOTPDevice

        from accounts.models import (
            OperatorMembership,
            PlatformUser,
            TerminalAssignment,
            User,
        )
        from audit.services import audit
        from bookings.models import Booking, PassengerRecord, Ticket
        from bookings.services import cancel_booking, create_booking, resolve_fare
        from bookings.signing import sign_ticket_payload
        from core.models import ReferenceData
        from crew.models import CrewCredential, CrewMember
        from incidents.models import RouteNotice
        from incidents.services import (
            dismiss_incident,
            report_incident,
            resolve_incident,
            verify_incident,
        )
        from manifests.models import BoardingEvent, Manifest
        from manifests.services import (
            generate_manifest,
            record_boarding,
            revoke_manifest,
        )
        from notifications.models import NotificationTemplate
        from notifications.services import deliver, queue_notification
        from offline.models import SyncDevice
        from offline.services import push_batch
        from operators.models import (
            EscalationContact,
            Operator,
            OperatorBranding,
            OperatorDocument,
            OperatorSetting,
        )
        from payments.models import CashSession, Payment
        from payments.services import (
            close_till,
            open_till,
            process_refund,
            process_webhook,
            record_payment,
            request_refund,
        )
        from routes.models import FareRule, Route
        from safety.models import ChecklistTemplate, ChecklistTemplateItem, SafetyHold
        from safety.services import start_run, submit_results
        from schedules.models import ScheduleException, ServiceSchedule
        from security_operations.services import (
            acknowledge_alert,
            detect_overdue,
            record_checkin,
            record_sms_checkin,
        )
        from terminals.models import Terminal
        from trips.models import Trip
        from trips.services import (
            assign_crew,
            create_trip,
            generate_trips,
            transition,
        )
        from vessels.models import Vessel, VesselDefect, VesselDocument

        now = timezone.now()
        today = now.date()

        # ------------------------------------------------------------------
        # helpers
        # ------------------------------------------------------------------
        def user(email, first, last, superuser=False):
            u, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "is_staff": superuser,
                    "is_superuser": superuser,
                },
            )
            if created or not u.has_usable_password():
                u.set_password(DEMO_PASSWORD)
                u.save(update_fields=["password"])
            return u

        def member(op, u, role):
            m, _ = OperatorMembership.objects.get_or_create(
                operator=op,
                user=u,
                defaults={
                    "role": role,
                    "status": OperatorMembership.Status.ACTIVE,
                },
            )
            return m

        def sell(
            trip,
            passengers,
            channel="counter",
            booked_by=None,
            contact_name="Walk-in",
            contact_phone="+234801",
        ):
            """Service-path booking for a sellable (future) trip."""
            return create_booking(
                operator=trip.operator,
                trip=trip,
                passengers=passengers,
                channel=channel,
                contact_name=contact_name,
                contact_phone=contact_phone,
                booked_by=booked_by,
            )

        def historic_booking(
            trip,
            passengers,
            *,
            status="confirmed",
            channel="counter",
            booked_by=None,
            boarded=False,
            scanned_by=None,
            boarded_at=None,
            contact_name="Historical",
            contact_phone="+234800",
        ):
            """Direct-ORM booking for a past trip (sales window closed):
            replicates create_booking's invariants — signed QR payloads,
            totals and sold_count."""
            booking = Booking.objects.create(
                operator=trip.operator,
                trip=trip,
                channel=channel,
                booked_by=booked_by,
                contact_name=contact_name,
                contact_phone=contact_phone,
                currency=trip.operator.currency,
                status=status,
            )
            total = 0
            for entry in passengers:
                passenger = PassengerRecord.objects.create(
                    operator=trip.operator,
                    booking=booking,
                    full_name=entry["full_name"],
                    phone=entry.get("phone", ""),
                    category=entry.get("category", "adult"),
                )
                fare = resolve_fare(trip, passenger.category)
                fare_minor = fare.amount_minor if fare else 0
                total += fare_minor
                ticket = Ticket.objects.create(
                    operator=trip.operator,
                    booking=booking,
                    passenger=passenger,
                    trip=trip,
                    fare_minor=fare_minor,
                    currency=trip.operator.currency,
                )
                ticket.qr_payload = sign_ticket_payload(ticket)
                if boarded:
                    ticket.status = Ticket.Status.BOARDED
                    ticket.boarded_at = boarded_at or trip.departure_at
                ticket.save()
                if boarded:
                    BoardingEvent.objects.create(
                        operator=trip.operator,
                        ticket=ticket,
                        trip=trip,
                        kind=BoardingEvent.Kind.BOARDED,
                        source=BoardingEvent.Source.ONLINE,
                        scanned_by=scanned_by,
                        occurred_at=boarded_at or trip.departure_at,
                    )
            booking.total_minor = total
            booking.save(update_fields=["total_minor", "updated_at"])
            if status == "confirmed":
                Trip.objects.filter(pk=trip.pk).update(sold_count=F("sold_count") + len(passengers))
            return booking

        def pass_checklist(trip, template, by):
            run = start_run(trip, template, performed_by=by)
            submit_results(
                run,
                [{"item": str(item.id), "passed": True} for item in template.items.all()],
            )
            return run

        # ------------------------------------------------------------------
        # 1. reference data + operators
        # ------------------------------------------------------------------
        call_command("seed_reference_data", stdout=self.stdout)
        cap_role, _ = ReferenceData.objects.get_or_create(
            kind="crew_role",
            code="captain",
            jurisdiction="NG",
            defaults={
                "label": "Captain",
                "metadata": {"requires_for_departure": True},
            },
        )
        if not cap_role.metadata.get("requires_for_departure"):
            cap_role.metadata = {**cap_role.metadata, "requires_for_departure": True}
            cap_role.save(update_fields=["metadata", "updated_at"])
        ReferenceData.objects.get_or_create(
            kind="payment_provider",
            code="sandbox",
            jurisdiction="NG",
            defaults={"label": "Sandbox gateway"},
        )

        lagoon, _ = Operator.objects.get_or_create(
            slug="lagoonline",
            defaults={
                "name": "Lagoonline Ferries Ltd",
                "status": Operator.Status.ACTIVE,
                "registration_number": "RC-1849203",
                "contact_email": "ops@lagoonline.example",
                "contact_phone": "+2347001234567",
            },
        )
        delta, _ = Operator.objects.get_or_create(
            slug="delta-coast",
            defaults={
                "name": "Delta Coast Marine",
                "status": Operator.Status.ONBOARDING,
                "contact_email": "hello@deltacoast.example",
            },
        )

        OperatorBranding.objects.get_or_create(
            operator=lagoon,
            defaults={
                "display_name": "Lagoonline",
                "primary_color": "#0B6E4F",
                "secondary_color": "#F2A007",
                "custom_domain": "tickets.lagoonline.example",
                "support_email": "support@lagoonline.example",
                "support_phone": "+2347001234567",
            },
        )
        OperatorBranding.objects.get_or_create(
            operator=delta,
            defaults={"display_name": "Delta Coast", "primary_color": "#1D4ED8"},
        )
        OperatorSetting.objects.get_or_create(
            operator=lagoon, key="overdue_grace_minutes", defaults={"value": 30}
        )
        OperatorSetting.objects.get_or_create(
            operator=lagoon,
            key="booking_hold_minutes",
            defaults={"value": 15},
        )

        for i, (name, phone, email) in enumerate(
            [
                ("Marine Safety Desk", "+234701110001", "safety@lagoonline.example"),
                ("Ops Manager On-call", "+234701110002", "oncall@lagoonline.example"),
            ],
            start=1,
        ):
            EscalationContact.objects.get_or_create(
                operator=lagoon,
                name=name,
                defaults={
                    "phone": phone,
                    "email": email,
                    "priority": i,
                    "verified_at": now - 30 * DAY,
                },
            )

        doc_specs = [
            (lagoon, "operating_licence", "verified"),
            (lagoon, "insurance_certificate", "verified"),
            (lagoon, "tax_clearance", "pending"),
            (delta, "operating_licence", "pending"),
        ]
        for op, doc_type, status in doc_specs:
            doc, created = OperatorDocument.objects.get_or_create(
                operator=op,
                document_type=doc_type,
                defaults={"status": status, "expires_at": today + 300 * DAY},
            )
            if created:
                doc.file.save(f"{doc_type}.pdf", _pdf(f"{doc_type}.pdf"))

        # ------------------------------------------------------------------
        # 2. people
        # ------------------------------------------------------------------
        admin = user("admin@waterway.local", "Platform", "Admin", superuser=True)
        PlatformUser.objects.get_or_create(user=admin, defaults={"role": "ops_admin"})

        ada = user("ada@lagoonline.dev", "Ada", "Okafor")
        dispatch = user("dispatch@lagoonline.dev", "Emeka", "Nnamdi")
        agent_marina = user("marina.counter@lagoonline.dev", "Funke", "Bello")
        agent_ikorodu = user("ikorodu.counter@lagoonline.dev", "Tunde", "Adebayo")
        bosun = user("bosun@lagoonline.dev", "Sule", "Garba")
        readonly = user("audit@lagoonline.dev", "Ngozi", "Eze")
        delta_owner = user("owner@delta.dev", "Kunle", "Ade")

        member(lagoon, ada, "owner")
        member(lagoon, dispatch, "dispatcher")
        m_agent_m = member(lagoon, agent_marina, "agent")
        m_agent_i = member(lagoon, agent_ikorodu, "agent")
        member(lagoon, bosun, "crew")
        member(lagoon, readonly, "readonly")
        member(delta, delta_owner, "owner")
        TOTPDevice.objects.get_or_create(user=ada, name="default", defaults={"confirmed": True})

        # ------------------------------------------------------------------
        # 3. network
        # ------------------------------------------------------------------
        def terminal(op, name, ttype, lat, lng, region="lagos"):
            t, _ = Terminal.objects.get_or_create(
                operator=op,
                name=name,
                defaults={
                    "terminal_type": ttype,
                    "latitude": lat,
                    "longitude": lng,
                    "region": region,
                    "address": f"{name} waterfront",
                },
            )
            return t

        marina = terminal(lagoon, "Marina Jetty", "jetty", "6.431900", "3.426500")
        ikorodu = terminal(lagoon, "Ikorodu Terminal", "terminal", "6.619400", "3.510500")
        cms = terminal(lagoon, "CMS Pier", "jetty", "6.453100", "3.395800")
        badagry = terminal(lagoon, "Badagry Wharf", "wharf", "6.416700", "2.883300")

        TerminalAssignment.objects.get_or_create(
            operator=lagoon, membership=m_agent_m, terminal=marina
        )
        TerminalAssignment.objects.get_or_create(
            operator=lagoon, membership=m_agent_m, terminal=cms
        )
        TerminalAssignment.objects.get_or_create(
            operator=lagoon, membership=m_agent_i, terminal=ikorodu
        )

        def route(op, origin, dest, name, minutes):
            r, _ = Route.objects.get_or_create(
                operator=op,
                origin=origin,
                destination=dest,
                defaults={"name": name, "estimated_duration_minutes": minutes},
            )
            return r

        r_marina_ikorodu = route(lagoon, marina, ikorodu, "Marina ⇄ Ikorodu Express", 45)
        r_cms_badagry = route(lagoon, cms, badagry, "CMS ⇄ Badagry Coastal", 90)
        r_marina_cms = route(lagoon, marina, cms, "Marina ⇄ CMS Shuttle", 15)

        for r, prices in [
            (r_marina_ikorodu, {"adult": 150000, "child": 75000, "student": 120000}),
            (r_cms_badagry, {"adult": 250000, "child": 125000}),
            (r_marina_cms, {"adult": 50000, "child": 25000}),
        ]:
            for category, amount in prices.items():
                FareRule.objects.get_or_create(
                    operator=lagoon,
                    route=r,
                    passenger_category=category,
                    defaults={
                        "amount_minor": amount,
                        "currency": "NGN",
                        "effective_from": today - 90 * DAY,
                    },
                )

        # ------------------------------------------------------------------
        # 4. fleet + crew
        # ------------------------------------------------------------------
        def vessel(op, name, reg, vtype, cap, home):
            v, _ = Vessel.objects.get_or_create(
                operator=op,
                name=name,
                defaults={
                    "registration_number": reg,
                    "vessel_type": vtype,
                    "capacity": cap,
                    "home_terminal": home,
                },
            )
            return v

        queen = vessel(lagoon, "MV Lagoon Queen", "LL-001", "ferry", 120, marina)
        adija = vessel(lagoon, "MV Adija", "LL-002", "ferry", 80, marina)
        seabird = vessel(lagoon, "Seabird II", "LL-007", "speedboat", 24, cms)
        rusty = vessel(lagoon, "MV Harbor Light", "LL-013", "ferry", 60, badagry)

        for v in (queen, adija, seabird):
            vd, created = VesselDocument.objects.get_or_create(
                operator=lagoon,
                vessel=v,
                document_type="seaworthiness_certificate",
                defaults={"status": "verified", "expires_at": today + 180 * DAY},
            )
            if created:
                vd.file.save("seaworthiness.pdf", _pdf("seaworthiness.pdf"))
        VesselDefect.objects.get_or_create(
            operator=lagoon,
            vessel=rusty,
            description="Starboard engine overheats above 70% throttle",
            defaults={
                "severity": "critical",
                "reported_by": bosun,
            },
        )
        VesselDefect.objects.get_or_create(
            operator=lagoon,
            vessel=adija,
            description="Cabin light flickering at stern",
            defaults={
                "severity": "minor",
                "reported_by": bosun,
                "status": "resolved",
                "resolved_at": now - 5 * DAY,
                "resolution_notes": "Ballast replaced",
            },
        )

        def crew(op, name, phone, role, u=None):
            c, _ = CrewMember.objects.get_or_create(
                operator=op,
                full_name=name,
                defaults={"phone": phone, "crew_role": role, "user": u},
            )
            return c

        cap_femi = crew(lagoon, "Capt. Femi Arowolo", "+234801111001", "captain")
        cap_bimpe = crew(lagoon, "Capt. Bimpe Sule", "+234801111002", "captain")
        deck_yemi = crew(lagoon, "Yemi Ojo", "+234801111003", "deckhand")
        crew(lagoon, "Sule Garba", "+234801111004", "deckhand", u=bosun)
        crew(lagoon, "Chidi Eze", "+234801111005", "engineer")
        crew(lagoon, "Musa Danjuma", "+234801111006", "deckhand")

        for c, ctype, status in [
            (cap_femi, "boat_master_licence", "verified"),
            (cap_bimpe, "boat_master_licence", "verified"),
            (deck_yemi, "swim_certificate", "pending"),
        ]:
            cred, created = CrewCredential.objects.get_or_create(
                operator=lagoon,
                crew_member=c,
                credential_type=ctype,
                defaults={
                    "status": status,
                    "reference_number": f"{ctype.upper()[:4]}-{c.full_name[:3].upper()}-22",
                    "expires_at": today + 400 * DAY,
                },
            )
            if created and status != "verified":
                cred.file.save("credential.pdf", _pdf("credential.pdf"))

        # ------------------------------------------------------------------
        # 5. safety
        # ------------------------------------------------------------------
        template, _ = ChecklistTemplate.objects.get_or_create(
            operator=lagoon,
            name="Pre-departure — all vessels",
            defaults={"vessel_type": "", "is_active": True},
        )
        for seq, label in enumerate(
            [
                "Life jackets counted and serviceable",
                "Fire extinguishers charged",
                "Engine and steering check complete",
                "Fuel level adequate for route",
                "Weather window confirmed",
                "Passenger manifest filed with terminal",
            ],
            start=1,
        ):
            ChecklistTemplateItem.objects.get_or_create(
                operator=lagoon, template=template, label=label, defaults={"sequence": seq}
            )

        # ------------------------------------------------------------------
        # 6. schedules → generated trips
        # ------------------------------------------------------------------
        sch_express, _ = ServiceSchedule.objects.get_or_create(
            operator=lagoon,
            route=r_marina_ikorodu,
            departure_time=datetime.time(7, 30),
            defaults={
                "days_of_week": [0, 1, 2, 3, 4],  # Mon-Fri
                "effective_from": today - 60 * DAY,
                "sales_cutoff_minutes": 30,
            },
        )
        sch_coastal, _ = ServiceSchedule.objects.get_or_create(
            operator=lagoon,
            route=r_cms_badagry,
            departure_time=datetime.time(14, 0),
            defaults={
                "days_of_week": [0, 2, 4, 6],  # Mon/Wed/Fri/Sun
                "effective_from": today - 30 * DAY,
            },
        )
        ScheduleException.objects.get_or_create(
            operator=lagoon,
            schedule=sch_coastal,
            date=today + 2 * DAY,
            defaults={"reason": "Dredging works at CMS pier"},
        )
        if not Trip.objects.for_operator(lagoon).filter(schedule__isnull=False).exists():
            made = generate_trips(sch_express, today + DAY, today + 7 * DAY)
            made += generate_trips(sch_coastal, today + DAY, today + 7 * DAY)
            audit(
                "schedule.trips_generated",
                actor=dispatch,
                operator=lagoon,
                extra={"count": len(made)},
            )

        # ------------------------------------------------------------------
        # 6b. delta-coast skeleton (tenant isolation is visible)
        # ------------------------------------------------------------------
        terminal(delta, "Warri Jetty", "jetty", "5.554400", "5.793200", region="delta")
        burutu = terminal(delta, "Burutu Landing", "jetty", "5.351000", "5.508200", region="delta")
        route(
            delta,
            Terminal.objects.for_operator(delta).get(name="Warri Jetty"),
            burutu,
            "Warri ⇄ Burutu",
            60,
        )
        vessel(
            delta,
            "MV Delta Star",
            "DC-001",
            "ferry",
            40,
            Terminal.objects.for_operator(delta).get(name="Warri Jetty"),
        )
        crew(delta, "Capt. Ovie Tsavwa", "+234809990001", "captain")

        # ------------------------------------------------------------------
        # 7. trip timeline — every state represented
        # ------------------------------------------------------------------
        if Booking.objects.for_operator(lagoon).exists():
            self.stdout.write(
                "Lagoonline already has bookings — timeline not re-seeded. "
                "Run `python manage.py flush` for a clean slate."
            )
            return

        def mk_trip(route, ves, dep_delta, arr_delta=None, **kw):
            dep = now + dep_delta
            arr = dep + (
                arr_delta or datetime.timedelta(minutes=route.estimated_duration_minutes or 45)
            )
            return create_trip(
                operator=lagoon,
                route=route,
                vessel=ves,
                departure_at=dep,
                arrival_est=arr,
                **kw,
            )

        # closed trip two days ago — full lifecycle with history
        t_closed = mk_trip(r_marina_ikorodu, queen, -2 * DAY + 3 * HOUR)
        assign_crew(t_closed, cap_femi)
        pass_checklist(t_closed, template, dispatch)
        transition(t_closed, "boarding")
        transition(t_closed, "ready")
        transition(t_closed, "departed")
        record_checkin(
            operator=lagoon,
            trip=t_closed,
            kind="position",
            method="web",
            reported_by=dispatch,
            note="Mid-channel, on schedule",
            occurred_at=t_closed.departure_at + datetime.timedelta(minutes=20),
        )
        transition(t_closed, "arrived")
        transition(t_closed, "closed")
        Trip.objects.filter(pk=t_closed.pk).update(
            departed_at=t_closed.departure_at,
            arrived_at=t_closed.arrival_est - datetime.timedelta(minutes=3),
            closed_at=t_closed.arrival_est + datetime.timedelta(minutes=40),
        )
        hist_pax = [
            [{"full_name": "Adaeze Obi", "category": "adult"}],
            [
                {"full_name": "Kelechi Mba", "category": "adult"},
                {"full_name": "Ada Mba", "category": "child"},
            ],
            [{"full_name": "Ibrahim Yusuf", "category": "adult"}],
            [
                {"full_name": "Blessing Okoro", "category": "adult"},
                {"full_name": "Emeka Okoro", "category": "adult"},
                {"full_name": "Junior Okoro", "category": "child"},
            ],
            [{"full_name": "Fatima Bello", "category": "adult"}],
        ]
        hist_bookings = []
        for i, pax in enumerate(hist_pax):
            hist_bookings.append(
                historic_booking(
                    t_closed,
                    pax,
                    contact_name=pax[0]["full_name"],
                    contact_phone=f"+23480{i}223344",
                    boarded=True,
                    scanned_by=agent_marina,
                    boarded_at=t_closed.departure_at - datetime.timedelta(minutes=15),
                )
            )
        # cash payment rows for yesterday's closed till
        yesterday_till = open_till(
            operator=lagoon,
            agent=agent_marina,
            terminal=marina,
            opening_float_minor=100000,
        )
        for b in hist_bookings[:3]:
            Payment.objects.create(
                operator=lagoon,
                booking=b,
                provider="cash",
                amount_minor=b.total_minor,
                currency="NGN",
                status="succeeded",
                recorded_by=agent_marina,
                cash_session=yesterday_till,
                confirmed_at=t_closed.departure_at - HOUR,
            )
        close_till(
            yesterday_till,
            declared_closing_minor=100000 + sum(b.total_minor for b in hist_bookings[:3]),
        )
        CashSession.objects.filter(pk=yesterday_till.pk).update(
            opened_at=t_closed.departure_at - 3 * HOUR,
            closed_at=t_closed.departure_at - HOUR,
        )
        generate_manifest(t_closed, generated_by=dispatch)

        # closed trip yesterday — includes a refunded booking
        t_refund = mk_trip(r_cms_badagry, adija, -DAY + 4 * HOUR)
        assign_crew(t_refund, cap_bimpe)
        pass_checklist(t_refund, template, dispatch)
        for to in ("boarding", "ready", "departed", "arrived", "closed"):
            transition(t_refund, to)
        refunded_booking = historic_booking(
            t_refund,
            [
                {"full_name": "Olumide Ajayi", "category": "adult"},
                {"full_name": "Sade Ajayi", "category": "adult"},
            ],
            contact_name="Olumide Ajayi",
            boarded=True,
            scanned_by=agent_ikorodu,
            boarded_at=t_refund.departure_at - datetime.timedelta(minutes=10),
        )
        paid_refund = Payment.objects.create(
            operator=lagoon,
            booking=refunded_booking,
            provider="cash",
            amount_minor=refunded_booking.total_minor,
            currency="NGN",
            status="succeeded",
            recorded_by=agent_ikorodu,
            confirmed_at=t_refund.departure_at - 2 * HOUR,
        )
        refund = request_refund(
            operator=lagoon,
            payment=paid_refund,
            amount_minor=refunded_booking.total_minor // 2,
            reason="One passenger no-show — partial courtesy refund",
            requested_by=agent_ikorodu,
        )
        process_refund(refund, approved_by=ada)
        historic_booking(
            t_refund,
            [{"full_name": "Pastor Eze", "category": "adult"}],
            boarded=True,
            scanned_by=agent_ikorodu,
            boarded_at=t_refund.departure_at - datetime.timedelta(minutes=8),
        )
        generate_manifest(t_refund, generated_by=dispatch)

        # cancelled this morning — weather
        t_cx = mk_trip(r_marina_cms, seabird, -5 * HOUR)
        transition(
            t_cx, "cancelled", actor=dispatch, reason="Heavy swell — marine notice to mariners"
        )

        # departed and OVERDUE right now: left 3h ago, was due in an hour
        # ago (30-min grace already elapsed) → detect_overdue fires.
        t_overdue = mk_trip(r_marina_ikorodu, adija, -3 * HOUR, arr_delta=2 * HOUR)
        assign_crew(t_overdue, cap_bimpe)
        pass_checklist(t_overdue, template, dispatch)
        for to in ("boarding", "ready", "departed"):
            transition(t_overdue, to)
        Trip.objects.filter(pk=t_overdue.pk).update(
            departed_at=now - 2 * HOUR - datetime.timedelta(minutes=30)
        )
        historic_booking(
            t_overdue,
            [
                {"full_name": "Wale Ogunleye", "category": "adult"},
                {"full_name": "Ngozi Ogunleye", "category": "adult"},
            ],
            boarded=True,
            scanned_by=agent_marina,
            boarded_at=now - 3 * HOUR,
        )
        overdue_assignment = t_overdue.crew_assignments.get()
        record_sms_checkin(
            code=overdue_assignment.sms_code,
            kind="position",
            phone=cap_bimpe.phone,
            body="CHK position",
        )
        alerts = detect_overdue(now)
        for alert in alerts:
            if alert.trip_id == t_overdue.id:
                acknowledge_alert(alert, user=dispatch)

        # arrived this morning — awaiting closeout dossier
        t_arrived = mk_trip(r_marina_ikorodu, queen, -6 * HOUR)
        assign_crew(t_arrived, cap_femi)
        pass_checklist(t_arrived, template, dispatch)
        for to in ("boarding", "ready", "departed", "arrived"):
            transition(t_arrived, to)
        Trip.objects.filter(pk=t_arrived.pk).update(
            departed_at=now - 5 * HOUR - datetime.timedelta(minutes=10),
            arrived_at=now - 4 * HOUR - datetime.timedelta(minutes=30),
        )
        for pax in (
            [{"full_name": "Chinwe Okeke", "category": "adult"}],
            [{"full_name": "Gbenga Lawal", "category": "adult"}],
        ):
            historic_booking(
                t_arrived,
                pax,
                boarded=True,
                scanned_by=agent_marina,
                boarded_at=now - 6 * HOUR,
            )
        record_checkin(
            operator=lagoon,
            trip=t_arrived,
            kind="arrived_safe",
            method="sms",
            assignment=t_arrived.crew_assignments.get(),
            reported_phone=cap_femi.phone,
            occurred_at=now - 4 * HOUR - datetime.timedelta(minutes=30),
        )
        generate_manifest(t_arrived, generated_by=dispatch)

        # BOARDING NOW — departs in ~75 min; this is the live demo surface
        t_now = mk_trip(r_marina_ikorodu, seabird, datetime.timedelta(minutes=75))
        assign_crew(t_now, cap_femi)
        pass_checklist(t_now, template, dispatch)
        transition(t_now, "boarding", actor=dispatch)

        if (
            not CashSession.objects.for_operator(lagoon)
            .filter(agent=agent_marina, status=CashSession.Status.OPEN)
            .exists()
        ):
            open_till(
                operator=lagoon,
                agent=agent_marina,
                terminal=marina,
                opening_float_minor=50000,
            )
        if (
            not CashSession.objects.for_operator(lagoon)
            .filter(agent=agent_ikorodu, status=CashSession.Status.OPEN)
            .exists()
        ):
            open_till(
                operator=lagoon,
                agent=agent_ikorodu,
                terminal=ikorodu,
                opening_float_minor=30000,
            )

        live_sales = [
            (agent_marina, [{"full_name": "Tola Fashola", "category": "adult"}]),
            (
                agent_marina,
                [
                    {"full_name": "Ify Nwosu", "category": "adult"},
                    {"full_name": "Somto Nwosu", "category": "child"},
                ],
            ),
            (agent_ikorodu, [{"full_name": "Damilola Ajayi", "category": "adult"}]),
            (
                agent_ikorodu,
                [
                    {"full_name": "Halima Sadiq", "category": "adult"},
                    {"full_name": "Zara Sadiq", "category": "adult"},
                    {"full_name": "Musa Sadiq", "category": "child"},
                ],
            ),
        ]
        live_bookings = []
        for agent, pax in live_sales:
            b = sell(
                t_now,
                pax,
                channel="counter",
                booked_by=agent,
                contact_name=pax[0]["full_name"],
                contact_phone=f"+23480{pax[0]['full_name'][-2:]}1122",
            )
            record_payment(
                operator=lagoon,
                booking=b,
                provider_code="cash",
                recorded_by=agent,
            )
            live_bookings.append(b)

        # one pending sandbox payment + one settled via webhook replay
        online_b = sell(
            t_now,
            [{"full_name": "Chuka Eze", "category": "adult"}],
            channel="online",
            contact_name="Chuka Eze",
            contact_phone="+23480998877",
        )
        # stays INITIATED — an abandoned online checkout is realistic
        record_payment(operator=lagoon, booking=online_b, provider_code="sandbox")
        online_b2 = sell(
            t_now,
            [{"full_name": "Amara Diallo", "category": "adult"}],
            channel="online",
            contact_name="Amara Diallo",
            contact_phone="+23480776655",
        )
        p2 = record_payment(
            operator=lagoon,
            booking=online_b2,
            provider_code="sandbox",
        )
        process_webhook(
            "sandbox",
            {
                "provider_ref": p2.provider_ref,
                "status": "succeeded",
            },
        )
        # webhook replay safety: same event again is a no-op
        process_webhook(
            "sandbox",
            {
                "provider_ref": p2.provider_ref,
                "status": "succeeded",
            },
        )

        # a booking created then cancelled — seat released back
        cancelled_b = sell(
            t_now, [{"full_name": "Ghost Passenger"}], channel="counter", booked_by=agent_marina
        )
        cancel_booking(cancelled_b)

        # boarding scans through the real HMAC-verifying path
        for b in live_bookings[:3]:
            for tk in b.tickets.all():
                record_boarding(
                    operator=lagoon,
                    qr_payload=tk.qr_payload,
                    trip=t_now,
                    scanned_by=agent_marina,
                )

        # versioned manifests: v1 generated, revoked, v2 current
        m_v1 = generate_manifest(t_now, generated_by=dispatch)
        revoke_manifest(m_v1, reason="Re-issued after late sale")
        generate_manifest(t_now, generated_by=dispatch)

        # scheduled trip +5h — has an open safety hold and an unpaid booking
        t_hold = mk_trip(r_cms_badagry, adija, 5 * HOUR)
        assign_crew(t_hold, cap_bimpe)
        SafetyHold.objects.get_or_create(
            operator=lagoon,
            trip=t_hold,
            reason="Tide gauge malfunction at CMS — pending inspection",
            defaults={"raised_by": dispatch},
        )
        sell(
            t_hold,
            [{"full_name": "Reserved Seat", "category": "adult"}],
            channel="online",
            contact_name="Reserved Seat",
            contact_phone="+2348055555",
        )

        # ------------------------------------------------------------------
        # 8. incidents, notices, notifications
        # ------------------------------------------------------------------
        inc1 = report_incident(
            operator=lagoon,
            reported_by=dispatch,
            trip=t_closed,
            category="mechanical",
            severity="medium",
            title="Port engine vibration on return leg",
            description="Noticeable vibration above 60% throttle; "
            "engineering inspection booked for tomorrow.",
            occurred_at=t_closed.departure_at + datetime.timedelta(minutes=30),
        )
        verify_incident(inc1, user=ada)
        inc2 = report_incident(
            operator=lagoon,
            reported_by=agent_ikorodu,
            category="passenger",
            severity="low",
            title="Passenger slip on wet gangway",
            description="Minor slip boarding at Ikorodu; no injury. "
            "Crew reminded to deploy anti-slip mat.",
            occurred_at=now - DAY,
        )
        resolve_incident(inc1, user=ada, notes="Mounts replaced; sea trial clean.")
        inc3 = report_incident(
            operator=lagoon,
            reported_by=agent_marina,
            category="security",
            severity="high",
            title="Unattended bag report — false alarm",
            description="Bag belonged to a passenger in the queue.",
            occurred_at=now - 2 * DAY,
        )
        dismiss_incident(inc3, user=dispatch, notes="Resolved at terminal level.")
        _ = inc2  # stays reported — queue depth is realistic

        RouteNotice.objects.get_or_create(
            operator=lagoon,
            route=r_marina_ikorodu,
            terminal=marina,
            title="Weekend dredging — expect 10 min delays",
            defaults={
                "body": "Dredgers operating near the Marina channel "
                "Saturday-Sunday. Boarding gates unchanged.",
                "severity": "warning",
                "is_published": True,
                "expires_at": now + 2 * DAY,
            },
        )
        RouteNotice.objects.get_or_create(
            operator=lagoon,
            route=r_cms_badagry,
            title="CMS pier resurfacing complete",
            defaults={
                "body": "Normal boarding resumes.",
                "severity": "info",
                "is_published": True,
                "expires_at": now - DAY,  # expired — must not leak publicly
            },
        )
        RouteNotice.objects.get_or_create(
            operator=lagoon,
            title="Draft: Eid timetable",
            defaults={
                "body": "Pending review.",
                "is_published": False,
                "expires_at": now + 10 * DAY,
            },
        )

        NotificationTemplate.objects.get_or_create(
            operator=lagoon,
            code="booking_confirmed",
            channel="sms",
            defaults={
                "subject": "Your Lagoonline ticket",
                "body": "Lagoonline: {{booking_ref}} confirmed for "
                "{{departure}}. Show QR {{ticket_refs}} at the gate.",
            },
        )
        n1 = queue_notification(
            operator=lagoon,
            code="booking_confirmed",
            context={
                "brand": "Lagoonline",
                "booking_ref": live_bookings[0].public_ref,
                "departure": t_now.departure_at.isoformat(),
                "ticket_refs": live_bookings[0].tickets.get().public_ref,
            },
            recipient_phone="+234801111999",
            related=live_bookings[0],
        )
        deliver(n1)

        # ------------------------------------------------------------------
        # 9. offline devices + a real synced batch
        # ------------------------------------------------------------------
        scanner1, _ = SyncDevice.objects.get_or_create(
            operator=lagoon,
            device_key="scanner-marina-01",
            defaults={
                "name": "Marina gate scanner 01",
                "terminal": marina,
                "registered_by": dispatch,
            },
        )
        lost, _ = SyncDevice.objects.get_or_create(
            operator=lagoon,
            device_key="scanner-old-99",
            defaults={
                "name": "Scanner lost at sea",
                "registered_by": dispatch,
                "status": "revoked",
            },
        )
        _ = lost
        unboarded = (
            Ticket.objects.for_operator(lagoon)
            .filter(
                trip=t_now,
                status=Ticket.Status.ISSUED,
            )
            .first()
        )
        if unboarded is not None:
            push_batch(
                operator=lagoon,
                device_key=scanner1.device_key,
                batch_id="demo-batch-001",
                events=[
                    {
                        "qr_payload": unboarded.qr_payload,
                        "kind": "boarded",
                        "client_event_id": uuid.uuid4(),
                    }
                ],
            )

        audit(
            "demo.seeded",
            actor=admin,
            operator=lagoon,
            extra={"tenant": lagoon.slug},
        )

        # ------------------------------------------------------------------
        # summary
        # ------------------------------------------------------------------
        from audit.models import AuditEvent

        counts = {
            "operators": Operator.objects.count(),
            "users": User.objects.count(),
            "memberships": OperatorMembership.objects.count(),
            "terminals": Terminal.objects.count(),
            "routes": Route.objects.count(),
            "fare_rules": FareRule.objects.count(),
            "schedules": ServiceSchedule.objects.count(),
            "vessels": Vessel.objects.count(),
            "crew": CrewMember.objects.count(),
            "trips": Trip.objects.count(),
            "bookings": Booking.objects.count(),
            "tickets": Ticket.objects.count(),
            "payments": Payment.objects.count(),
            "cash_sessions": CashSession.objects.count(),
            "boarding_events": BoardingEvent.objects.count(),
            "manifests": Manifest.objects.count(),
            "notifications": __import__(
                "notifications.models", fromlist=["Notification"]
            ).Notification.objects.count(),
            "audit_events": AuditEvent.objects.count(),
        }
        self.stdout.write(self.style.SUCCESS("\nDemo dataset seeded:"))
        for k, v in counts.items():
            self.stdout.write(f"  {k:<18}{v}")
        self.stdout.write(
            self.style.SUCCESS(
                f"\nLogins (password '{DEMO_PASSWORD}'):\n"
                "  admin@waterway.local            — platform superuser (/admin)\n"
                "  ada@lagoonline.dev              — operator owner (MFA enrolled)\n"
                "  dispatch@lagoonline.dev         — dispatcher\n"
                "  marina.counter@lagoonline.dev   — counter agent (Marina)\n"
                "  ikorodu.counter@lagoonline.dev  — counter agent (Ikorodu)\n"
                "  audit@lagoonline.dev            — read-only\n"
                "  owner@delta.dev                 — Delta Coast owner (onboarding)\n"
                f"\nLive surface: trip '{t_now.public_ref}' is BOARDING, departs "
                "~75 min out; trip "
                f"'{t_overdue.public_ref}' is overdue with an acknowledged alert."
            )
        )
