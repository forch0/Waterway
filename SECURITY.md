# Security Policy

Waterway handles passenger manifests, payment records and sensitive
operational data for real transport services. We treat security reports with
corresponding seriousness.

## Reporting a vulnerability

**Do not open a public issue for security vulnerabilities.**

Email: `security@waterway.example` *(replace with the real contact before any
public release)*

Please include:

- Description of the issue and its impact
- Steps to reproduce / proof of concept
- Affected component (API, sync, payments, manifests, …)

We will acknowledge receipt within 72 hours, assess severity, and coordinate
disclosure with the reporter. We commit to not pursuing legal action against
good-faith security research conducted within this policy.

## Scope

Particularly sensitive areas — treat findings here as high severity:

- Manifest and incident record access control
- Ticket signature forgery or replay
- Payment webhook verification and idempotency
- Cross-tenant (operator) data access — IDOR/BOLA
- Offline sync event injection or duplication
- Escalation-contact tampering

## Handling standards (for contributors)

- Secrets never enter source control or logs — `.env` is gitignored and
  `.env.example` is the only committed env file.
- Passenger PII is redacted from application logs.
- All payment webhooks are signature-verified and replay-protected.
- Sensitive writes produce append-only `AuditEvent` records.
- Dependencies are scanned in CI (`pip-audit`); high/critical findings block
  release.

## Supported versions

| Version | Supported |
|---|---|
| unreleased / pre-1.0 | Best effort — pre-launch |
