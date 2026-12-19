# Operations Runbook

This runbook defines the staging controls and pilot gates for the to-do list
tracker. It is an execution checklist, not a record of completed validation.
Staging evidence must be attached to the release record before pilot approval.

## Automated Verification

Run the BuildIQ build, lint, unit/contract/integration coverage and CVE gates
for every release candidate. The TASK-008 suites cover:

- Managed identity callback outcomes, logout, access denial, CSRF protection,
  idle expiry and absolute session expiry.
- Task create/list/update/delete API shapes, title and date validation,
  defaults, explicit status updates, full-list counts and title-only search.
- Two-account isolation for list results, direct IDs and write attempts.
- Missing, invalid and foreign task IDs returning indistinguishable not-found
  behavior.
- Durable deletion intent, interrupted delete replay, ledger failure behavior
  and recovery boundary constants.
- Local preview seed lifecycle using synthetic credentials only.
- Frontend local-date projection at local midnight with no UTC date drift.

## Security Audit

Security audit events are restricted operator records retained for 90 days.
Allowed fields are timestamp, event type, outcome, correlation ID and identity
issuer/subject when present. Events include invitation/sign-in attempts,
callback validation, recovery-related access decisions, access denial and
logout.

Audit records must not include task titles, descriptions, search terms,
credentials, invitation or recovery links, token values, raw callback query
strings, cookies, request or response bodies, database bindings or routine task
mutation history.

## Operational Logs And Metrics

Operational logs and metrics are separate from security audit records. They may
include route template, category, duration, correlation ID, health state,
latency and error volume. They must not include task IDs, task content, user
labels or per-user metric labels.

Before pilot, route outage, API-error and backup-failure alerts to the
implementation owner during approved business hours and exercise the routing in
staging. Record the alert threshold, escalation path and business-hours
calendar as release evidence.

## Staging Controls

Use only synthetic staging data. Staging must have isolated identity, secrets,
application state, database, deletion ledger and backups. Verify encryption for
state resources and backups before any pilot approval.

Required staging exercises:

- Invitation, sign-in, recovery and access-denial audit events with permitted
  fields only.
- Session expiry at idle and absolute boundaries, plus audit retention expiry.
- Encrypted backup restore from an older backup that includes a seeded deleted
  task.
- Interrupted delete, repeated replay and deletion-ledger failure scenarios.
- Independent deletion-ledger retention outside the live task restore boundary.
- Backup retention capped at seven days.
- Representative sign-in, list and save after restore replay and before
  verified reopen.

Recovery targets are gates: reopen within one business day of declaration and
saved-change loss no greater than 24 hours. Do not mark these as passed until a
dated staging drill record exists.

## Performance Gate

Measure list, create and edit p95 latency separately through HTTPS ingress at
20 authenticated concurrent sessions and 500 tasks per account. Report total
requests, p95, maximum latency and errors for each operation. This runbook does
not claim the load gate has passed.

## Pilot Onboarding

Pilot instructions must cover sign-in, first task creation, overdue date
behavior and the rule that no regulated data, credentials or secrets may be
entered. Staff manually enter needed tasks.

The business owner and implementation owner must agree on ownership, support,
manual adoption measurement, baseline/nonresponse handling and residual privacy
risk before broader invitations. The primary adoption KPI is the approved name
tracker beginning at broader invitations; baseline and response coverage are
reported outside the app.

## Release Gates And Open Questions

The following unresolved questions are release gates, not already-passed tests:

- ARC-OQ-001: approved services, region, PostgreSQL major version, state,
  secrets and audit integrations.
- ARC-OQ-003: offboarding, session revocation and identity/live-task retention.
- ARC-OQ-004: marker expiry, restore coordination and reopen proof.
- ARC-OQ-005: load mix, duration, alert thresholds, escalation and calendar.

This feature intentionally does not add IaC, rollback automation or an SBOM.
