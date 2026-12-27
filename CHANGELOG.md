# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Product Requirements Document v1.2 — operator-first platform scope,
  white-label multi-tenancy, offline strategy, security & privacy model
- Backend implementation plan — 18 phased engineering documents covering
  scaffold, tenancy, RBAC, all domain modules, offline sync, security
  hardening and pilot go-live criteria
- Repository skeleton: README, LICENSE (proprietary), SECURITY, CONTRIBUTING,
  .gitignore

### Decisions

- Modular monolith on Django 5 + DRF + PostgreSQL + Redis + Celery
- Guest-only passenger checkout — no passenger accounts in MVP
- Online-only ticket sales for MVP; offline mode covers manifest download,
  boarding validation and event capture via signed QR payloads
- Point-to-point routes for MVP; schema reserved for RouteStop segments
- Human-in-the-loop escalation only — no automated emergency dispatch
