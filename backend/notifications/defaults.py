"""Built-in notification templates (14 doc).

The registry *is* the quiet-content boundary (PRD §7.11/§14): a
notification can only exist for a code registered here — operators can
override wording per template but can't invent codes that would smuggle
sensitive content (manifest data, incident details) into channels.
"""

DEFAULT_TEMPLATES: dict[str, dict] = {
    "booking_confirmed": {
        "channel": "sms",
        "subject": "Booking confirmed",
        "body": (
            "{{brand}}: booking {{booking_ref}} confirmed for "
            "{{departure}} — {{tickets}} ticket(s). Ref: {{booking_ref}}."
        ),
    },
    "booking_cancelled": {
        "channel": "sms",
        "subject": "Booking cancelled",
        "body": "{{brand}}: booking {{booking_ref}} was cancelled. Contact us for refunds.",
    },
    "trip_delayed": {
        "channel": "sms",
        "subject": "Trip delayed",
        "body": "{{brand}}: your {{departure}} departure is delayed — {{reason}}.",
    },
    "trip_cancelled": {
        "channel": "sms",
        "subject": "Trip cancelled",
        "body": "{{brand}}: your {{departure}} departure was cancelled — {{reason}}.",
    },
    "overdue_alert": {
        "channel": "sms",
        "subject": "Overdue trip",
        "body": (
            "{{brand}} ops: trip {{trip_ref}} is past its arrival estimate "
            "with no check-in. Please follow escalation procedure."
        ),
    },
    "staff_invitation": {
        "channel": "email",
        "subject": "You've been invited to {{brand}}",
        "body": "Accept your invitation: {{invite_url}}",
    },
}

FALLBACK_ORDER = ("sms", "email")  # try preferred, then the other if known
