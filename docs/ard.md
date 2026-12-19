# Architecture Requirements Document (ARD)

## Document Metadata

- **Product/Application:** To-Do List Tracker
- **Version:** 1.1

---

## 1. Architecture Summary

Deliver one application specification and one feature, **FEAT-001 — Private Task Management**. A React dashboard and FastAPI API share one origin on a managed cloud application platform. A managed identity provider handles invitation-only account creation, sign-in, and recovery. FastAPI keeps identity tokens off the browser and uses an opaque session cookie. Managed PostgreSQL stores each task under its owner so an invited staff member can access the same list across devices without exposing it to other accounts.

The architecture prioritizes account isolation, low operational overhead, and predictable recovery. Confirmed deletes remove tasks from the live database without offering staff a restore action. A separate deletion ledger prevents older backups from bringing those tasks back.

## 2. Architecture Drivers

- **PRD-FR-001** — Invited staff need individual accounts and the same private task list across devices. Signed-out tracker and dashboard entry points must show a welcome screen without task data or an automatic provider redirect. The **Sign in** button starts provider sign-in, and an unsuccessful provider return shows a brief message and the same retry action.
- **PRD-FR-002, PRD-FR-003** — Staff need a simple dashboard and task form with a required title, optional description and date-only due date, and clear defaults.
- **PRD-FR-004, PRD-FR-005** — Edits, confirmed deletion, and reversible status changes must persist.
- **PRD-FR-006, PRD-FR-007** — Search and status filters narrow the visible list without changing whole-list counts. Overdue is determined by the viewing device’s local date.
- **PRD-NFR-001** — Signed-out users and other staff accounts must not read or modify an owner’s tasks, directly or indirectly.
- **CON-001, CON-002** — Deliver one specification and one feature for a small business; no fixed date, budget cap, or existing platform requirement has been identified.

## 3. Architecture Principles

1. Enforce ownership on the server for every task operation; browser controls are not an authorization boundary.
2. Prefer managed infrastructure and a single application deployment; separate storage where a different recovery lifecycle requires it.
3. Reuse established repository and platform patterns where appropriate.
4. Keep presentation, orchestration, domain, integration, and persistence concerns separated.

## 4. System Context

### 4.1 Actors

- **Invited staff member** — Accepts an invitation, signs in or recovers access, and manages only their own tasks.
- **Designated business administrator** — Sends invitations using the managed identity service. This role does not grant access to staff task lists through the tracker.
- **Designated implementation owner** — Recommends providers, operates the managed services, investigates alerts during business hours, and coordinates recovery.
- **Business rollout owner** — Coordinates the staff pilot, broader rollout, and adoption survey outside the tracker.

### 4.2 External Systems

| ID | System | Purpose | Interface | Owner |
|---|---|---|---|---|
| EXT-001 | Managed identity service | Invitations, identity verification, sign-in, recovery, and identity event records | Provider console, OpenID Connect, and provider event interface; exact event mechanism TBD (ARC-OQ-001) | Provider operates service; designated business administrator manages invitations; implementation owner configures integration |
| EXT-002 | Managed PostgreSQL | Authoritative task storage and encrypted disaster-recovery backups | PostgreSQL over TLS and managed backup/restore interface | Provider operates service; implementation owner owns schema, access policy, and recovery procedure |
| EXT-003 | Managed cloud application platform | Application ingress, runtime, secrets, telemetry, and alert routing | HTTPS ingress and platform management interfaces | Provider operates platform; implementation owner owns application operation |
| EXT-004 | Managed state store outside the task database’s restore boundary | Server-side sessions and durable deletion records with separate lifecycles | Authenticated service interface over TLS; exact mechanism TBD (ARC-OQ-001) | Provider operates service; implementation owner owns access, expiry, and recovery controls |

## 5. Technology Stack

| Layer | Technology | Version/Constraint | Rationale |
|---|---|---|---|
| Frontend | React | Use the repository-supported React stack | Standard frontend technology stack for generated applications. |
| Backend | FastAPI | Use the repository-supported FastAPI stack | Standard backend API technology stack for generated applications. |
| Data | Managed PostgreSQL | Supported major version TBD (ARC-OQ-001); one task table with explicit owner identity | Provides transactional writes, typed dates, and owner-scoped queries without database server maintenance. |
| Hosting | Managed cloud application platform | Provider and region TBD (ARC-OQ-001); same HTTPS origin for dashboard and API in staging and production | Reduces server maintenance and supports same-origin sessions. |
| Identity and operational state | Managed identity service and separate managed state store | Products TBD (ARC-OQ-001); invitation-only identity and state independent of task database restore | Keeps credential handling out of the app and prevents a task database restore from restoring old sessions or losing deletion records. |

## 6. Logical Architecture

### 6.1 Components

#### COMP-001 — React Dashboard

- **Responsibility:** Render task rows, forms, confirmation, status filters, title search, and counts. Distinguish an empty list from no search results. Keep unsaved form values on save failure. Render a task-data-free welcome screen on signed-out tracker and dashboard entry, with a **Sign in** button and, after an unsuccessful provider return, a brief sign-in-not-completed message. Initiate provider sign-in from the tracker only when the visitor selects **Sign in**.
- **Inputs:** Staff interaction, device-local date, authenticated task responses, and the app’s session and sanitized sign-in outcome.
- **Outputs:** The welcome screen, explicit sign-in navigation, same-origin task requests, and the visible dashboard.
- **Dependencies:** COMP-002, COMP-003.
- **Repository Area:** TBD (ARC-OQ-002).

#### COMP-002 — Identity and Session Adapter

- **Responsibility:** Integrate with managed sign-in; establish and expire sessions; provide the verified owner identity and CSRF protection to task routes. Resolve the browser’s session for tracker and dashboard entry without starting provider sign-in, and route unsuccessful provider returns to the welcome screen.
- **Inputs:** Explicit sign-in navigation, provider callback, browser session cookie, and CSRF proof for protected actions.
- **Outputs:** Authenticated owner context, session lifecycle responses, and authentication or access-denial outcomes, including a sanitized sign-in-not-completed outcome for the welcome screen.
- **Dependencies:** EXT-001, EXT-004.
- **Repository Area:** TBD (ARC-OQ-002).

#### COMP-003 — FastAPI Task Service

- **Responsibility:** Validate and authorize task requests, apply task defaults, and coordinate durable writes and confirmed deletion.
- **Inputs:** Verified owner context, task ID and payload, or a confirmed delete request issued by the dashboard.
- **Outputs:** Owner-scoped task representations, mutation results, and sanitized errors.
- **Dependencies:** COMP-002, COMP-004, COMP-005.
- **Repository Area:** TBD (ARC-OQ-002).

#### COMP-004 — Task Repository

- **Responsibility:** Persist tasks and constrain every application read and write by verified owner identity.
- **Inputs:** Owner-scoped task queries and mutations from the task service.
- **Outputs:** Committed task records, the owner’s list, or a not-found result.
- **Dependencies:** EXT-002.
- **Repository Area:** TBD (ARC-OQ-002).

#### COMP-005 — Deletion and Recovery Control

- **Responsibility:** Record authorized deletion intent durably, reconcile interrupted deletes, and prevent deleted tasks from becoming visible after a restore.
- **Inputs:** Authorized task IDs, usable-backup inventory, and a restored database in isolation.
- **Outputs:** Durable deletion markers and reconciliation results used to decide whether the database can reopen to staff.
- **Dependencies:** COMP-004, EXT-002, EXT-004.
- **Repository Area:** TBD (ARC-OQ-002).

### 6.2 Data Flow

1. The business administrator invites a staff member in EXT-001. The staff member accepts and completes provider-hosted enrollment. When a signed-out visitor opens the tracker or a dashboard bookmark, COMP-001 shows the welcome screen without task data or provider navigation. Selecting **Sign in** sends the browser through COMP-002 to the provider’s login page. On a successful callback for an invited account, COMP-002 validates the callback, creates a server-side session, and redirects to the private dashboard; the browser receives only an opaque cookie. If the provider returns without completing sign-in, COMP-002 issues no session and returns the visitor to the welcome screen with a generic message and **Sign in** available to start a fresh attempt.
2. COMP-001 requests the signed-in owner’s complete list. COMP-003 obtains the owner from COMP-002 and reads only that owner’s rows through COMP-004. The browser computes summary counts from the full snapshot before applying case-insensitive title substring search and status filters. Opening or revisiting the dashboard uses the viewing device’s current local date.
3. The dashboard submits a create, edit, or status change. The API validates input and waits for the database commit before reporting success. The dashboard updates the list and counts from saved data. Another device sees the current saved list on its next dashboard fetch; live push is not required.
4. The dashboard requests deletion only after staff confirm. The service verifies ownership, records durable intent outside the task database, and hard-deletes the live row before reporting success. An interrupted operation is reconciled under ARD-DEC-005.
5. During database recovery, restore to an isolated database, replay applicable deletion markers, and verify their task IDs are absent before reopening staff access.

## 7. Architecture Decisions

### ARD-DEC-001 — Single Managed Deployment and Relational Task Store

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-FR-003, PRD-NFR-001

**Decision**

Deploy React and FastAPI under one HTTPS origin on a managed platform. Use managed PostgreSQL with one task table, an owner key on every row, and an index supporting owner-scoped listing.

**Rationale**

The private list needs durable, structured data across devices, but the feature does not warrant a distributed task backend.

**Consequences**

- Application hosting, database, and identity can be selected independently if they meet the architecture controls. The implementation owner recommends services for business approval before staging.

**Alternatives Considered**

- Self-managed VM and document storage: not selected in favor of managed hosting and relational persistence.

### ARD-DEC-002 — Managed Invitation-Only Identity and Same-Origin Sessions

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-NFR-001

**Decision**

Disable public registration. The designated business administrator sends invitations through the managed identity service, which handles sign-in and recovery. Signed-out visits to the tracker or a dashboard bookmark show the tracker welcome screen without task data or an automatic provider redirect. The welcome screen’s **Sign in** button opens the provider’s login page; unsuccessful provider returns show the welcome screen with a generic message and the same button for retry. FastAPI uses server-side sessions with 30 minutes of inactivity expiry and an 8-hour absolute maximum. An expired app session requires fresh provider authentication rather than silent renewal.

**Rationale**

The business controls enrollment without maintaining password or recovery workflows, and the browser does not handle identity tokens.

**Consequences**

- The selected provider must support invitation-only admission, recovery, event retrieval, and fresh authentication when the app session expires.

**Alternatives Considered**

- Application-managed invitations and credentials, or browser-held bearer tokens: not selected because they add credential handling or expose tokens to browser code.

### ARD-DEC-003 — Server-Owned Authorization and Client-Side Dashboard Views

- **Status:** Proposed (assumption)
- **Related Requirements:** PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-FR-005, PRD-FR-006, PRD-FR-007, PRD-NFR-001

**Decision**

Return the complete authorized task list to the dashboard. Derive counts from that list and apply status and case-insensitive title filtering in React. Persist due dates as calendar dates without offsets. Compute overdue as Pending with a due date strictly before the viewing device’s local date.

**Rationale**

A single authorized snapshot keeps counts and list views consistent and applies the local date without storing a staff time-zone profile.

**Consequences**

- Whole-list transfer must meet ARD-OPS-001 at the agreed staging dataset size; that size is not a per-account task limit. Reassess the API design if observed list sizes make this approach too costly.

**Alternatives Considered**

- Server-side search, filtering, and a separate aggregate query: more suitable for much larger lists but adds request and date-context complexity for the initial feature.

### ARD-DEC-004 — Environments, Backups, and Operational Ownership

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-FR-004, PRD-NFR-001

**Decision**

Use local development, isolated staging with test data, and production for both pilot and broader rollout. Retain encrypted backups containing deleted content for up to 7 days. Target at most 24 hours of saved changes lost and service restored within one business day of incident declaration. Route outage, API-error, and backup-failure alerts to the implementation owner during business hours.

**Rationale**

Staging supports realistic verification without using staff content. The recovery limits balance recoverability against retention of confidential data.

**Consequences**

- Backup coverage and test restores must demonstrate both recovery targets. Alert coverage is not a round-the-clock support commitment.

**Alternatives Considered**

- Development plus production only, or 30-day backups: not selected because they reduce safe validation or retain deleted content longer.

### ARD-DEC-005 — Restore-Safe Permanent Deletion

- **Status:** Accepted for the separate ledger; write and reconciliation protocol proposed (assumption)
- **Related Requirements:** PRD-FR-004, PRD-NFR-001

**Decision**

After checking ownership, durably record the confirmed delete intent by immutable task ID before deleting the live row. Treat a persisted intent as authorization to finish that same deletion if the request is interrupted; do not report success until the live delete commits. If the ledger cannot accept the write, do not start the live delete. Reconcile persisted intents idempotently against the live database and reapply relevant markers to all restored candidates before serving traffic. If reconciliation cannot be verified, keep the restored database closed to staff traffic.

**Rationale**

A task backup can predate a confirmed deletion. Recording intent first avoids acknowledging a deletion that an older backup could later reverse.

**Consequences**

- If the outcome is uncertain after confirmation, the dashboard must report uncertainty and refresh or allow retry; it must not promise that the task remains. Markers must outlast every usable backup that could resurrect the row, including a restore in progress. The ledger holds no task content and is not a routine task audit trail.

**Alternatives Considered**

- Rely on the backup service alone: not selected because restoring a snapshot does not by itself prove that previously deleted rows stay deleted.

### ARD-DEC-006 — Content-Free Account and Access Audit

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-NFR-001

**Decision**

Record invitation, sign-in, recovery, and access-denial events. Retain them for 90 days without task titles, descriptions, or routine task change records.

**Rationale**

Supports investigation of account and access issues without creating another copy of sensitive task content.

**Consequences**

- Provider and application event retention must be configured or normalized into one controlled audit destination that meets the retention and content restrictions.

**Alternatives Considered**

- Audit all task creates and edits by identifier: not selected because routine task activity is outside the agreed audit scope.

## 8. API and Integration Architecture

The operation names and response shapes below are proposed contracts (assumption).

### ARD-API-001 — Identity and Session

- **Type:** REST
- **Operation/Topic:** `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout`; provider-hosted invitation and recovery flows.
- **Provider:** COMP-002 with EXT-001.
- **Consumers:** Staff browser and the managed identity service.
- **Authentication:** Provider authorization-code flow with PKCE, state, and nonce; secure cookie session after validated callback. Logout requires CSRF protection.
- **Versioning:** App-owned auth routes; negotiate the supported provider integration version before staging (ARC-OQ-001).

**Request/Input Contract**

The welcome screen’s **Sign in** button navigates to `GET /auth/login`, which starts a fresh identity flow and redirects to the managed provider’s login page. Signed-out visits to the tracker or a dashboard bookmark do not invoke this route automatically. The callback receives the provider’s authorization code and correlation parameters on success, or a provider error or cancellation outcome when sign-in does not complete. Logout takes the existing session and CSRF proof. Invitations are issued in the provider console, not by a public tracker endpoint.

**Response/Output Contract**

Successful callback establishes a session and redirects to the dashboard. Logout invalidates server-side state, clears the cookie, and returns to the welcome screen. Account recovery is provider-hosted.

**Error Handling**

Reject expired, invalid, replayed, or non-invited callbacks without issuing a session. When the provider returns without a successful sign-in, redirect to the tracker welcome screen with only an app-controlled outcome for a brief sign-in-not-completed message and a **Sign in** button. Do not forward provider error details, disclose account existence or token details, or automatically retry. Selecting **Sign in** starts a fresh provider flow. Missing or expired sessions on task routes return `401`.

### ARD-API-002 — Private Task List and Mutations

- **Type:** REST
- **Operation/Topic:** `GET /api/v1/tasks`, `POST /api/v1/tasks`, `PATCH /api/v1/tasks/{task_id}`, `DELETE /api/v1/tasks/{task_id}`.
- **Provider:** COMP-003.
- **Consumers:** COMP-001.
- **Authentication:** Verified session on every request; CSRF proof on mutations; ownership derived from the authenticated session.
- **Versioning:** `/api/v1`; breaking contract changes use a new version.

**Request/Input Contract**

List takes no caller-supplied owner. Create takes a nonblank title plus optional description, date-only due date, and priority. Missing priority defaults to Medium; create sets status to Pending. Patch takes only editable fields, including explicit Pending or Completed status; null clears description or due date. Delete takes the task ID from the dashboard’s confirmed action. Ownership and task IDs cannot be assigned or changed by the caller.

**Response/Output Contract**

List returns the complete owner-scoped snapshot. Each representation includes task ID, title, nullable description and due date, priority, and status. Create returns `201` and edit returns `200`, each with the committed representation. A confirmed, committed delete returns `204`. The dashboard calculates counts separately from displayed results using the same snapshot.

**Error Handling**

Return `401` for missing or expired sessions, `403` for failed CSRF validation, `404` for missing or foreign task IDs, and `422` for invalid input. Do not disclose foreign task existence. For dependency failures, return a sanitized service error and keep unsaved form values in the browser. Do not automatically retry creates after an ambiguous timeout; refresh the list before offering a manual retry. Status updates set the requested state rather than toggling on the server. Repeated deletion must not recreate or modify data; if a retry returns `404` after an uncertain result, refresh the owner’s list.

## 9. Data Architecture

### DATA-001 — Task

- **Purpose:** Store the immutable task ID, immutable owner key, title, optional description, optional date-only due date, priority (`Low`, `Medium`, `High`), and status (`Pending`, `Completed`).
- **System of Record:** Managed PostgreSQL, EXT-002.
- **Classification:** Confidential.
- **Retention:** A confirmed, successful deletion removes the row immediately from the live database. Encrypted backups may retain it for up to 7 days; there is no staff-facing restore. General retention for live tasks and offboarded accounts is TBD (ARC-OQ-003).
- **Key Relationships:** Each task belongs to one verified issuer-and-subject identity, never to an email address supplied by the browser.

### DATA-002 — Staff Identity and Application Session

- **Purpose:** Admit invited staff and bind each authenticated request to a stable owner key.
- **System of Record:** EXT-001 for identity and enrollment; EXT-004 for application sessions.
- **Classification:** Confidential; session and identity token material is Restricted (assumption).
- **Retention:** Sessions expire after 30 minutes of inactivity or 8 hours from creation, whichever comes first, and are invalidated on logout. Identity record and offboarding retention TBD (ARC-OQ-003).
- **Key Relationships:** One identity may have multiple sessions and own multiple tasks; sessions have no copy of task content.

### DATA-003 — Account and Access Audit Event

- **Purpose:** Record event type, timestamp, outcome, and permitted identity or correlation identifiers for invitation, sign-in, recovery, and access denial.
- **System of Record:** Provider and application audit destination; exact destination TBD (ARC-OQ-001).
- **Classification:** Confidential (assumption).
- **Retention:** 90 days.
- **Key Relationships:** Correlate with an identity or request where available; neither task content nor routine task mutation history is required.

### DATA-004 — Deletion Marker

- **Purpose:** Store the minimum data needed to finish a confirmed delete and prevent resurrection on restore: immutable task ID and deletion lifecycle metadata.
- **System of Record:** Independent durable ledger in EXT-004.
- **Classification:** Confidential (assumption).
- **Retention:** Short-lived; expire only after no usable backup or restore in progress can reintroduce the row. Exact expiry and restore coordination TBD (ARC-OQ-004).
- **Key Relationships:** Refers to one immutable, non-reused task ID. No title, description, or task history is stored.

### Data Migration

- **Required:** No.
- **Approach:** Staff manually enter still-needed tasks. No import, migration job, or integration with notes, messaging, or spreadsheets.

## 10. Security Architecture

### ARD-SEC-001 — Invitation-Only Identity and Session Protection

- **Related Requirements:** PRD-FR-001, PRD-NFR-001

The implementation must:

- Validate the provider callback and invitation eligibility before issuing a session. Use a randomly generated opaque cookie with `Secure`, `HttpOnly`, and `SameSite=Lax`, without a broad domain scope. Enforce idle and absolute expiry on the server and verify CSRF proof and same-origin requests on state-changing routes.

The implementation must not:

- Enable public registration, store provider tokens in browser storage, or silently issue a new app session when fresh authentication is required.

### ARD-SEC-002 — Task Isolation and Content Handling

- **Related Requirements:** PRD-FR-003, PRD-FR-004, PRD-FR-005, PRD-FR-006, PRD-FR-007, PRD-NFR-001

The implementation must:

- Scope task list and mutations to the verified owner at the API and repository layers. Use parameterized queries and restrict database privileges. Render task content as text and keep authenticated task responses out of shared and persistent browser caches.

The implementation must not:

- Trust a caller-supplied owner or reveal whether a foreign task ID exists. Do not log task content or provide a staff-facing restore. Staff onboarding must make clear that regulated data and credentials do not belong in tasks.

### ARD-SEC-003 — Secrets, Encryption, and Audit Boundaries

- **Related Requirements:** PRD-FR-001, PRD-NFR-001

The implementation must:

- Use managed secrets and separate credentials across environments. Encrypt data in transit and at rest, including backups and operational state. Limit audit access to authorized operators and enforce the 90-day retention policy.

The implementation must not:

- Store secrets in source control, client bundles, or telemetry. Do not log task titles, descriptions, search text, credentials, invitation or recovery links, token values, cookies, or routine task mutation records.

### Security Controls

- **Authentication:** Managed invitation-only identity; server-side session and CSRF controls per ARD-SEC-001.
- **Authorization:** Verified immutable owner identity and owner-scoped reads and writes per ARD-SEC-002.
- **Secrets Management:** Managed secret store, least-privilege service identities, and environment separation; provider configuration TBD (ARC-OQ-001).
- **Encryption:** HTTPS for browser and provider traffic, TLS for database and state-store connections, managed at-rest encryption for task data, state, backups, and audit records.
- **Audit Logging:** Invitation, sign-in, recovery, and access-denial events only, with content restrictions and 90-day retention.
- **Dependency/CVE Scanning:** Enforced by BuildIQ's build checks
- **SBOM:** Not in scope for now

## 11. Reliability, Performance, and Scalability

### ARD-OPS-001 — Staging Task API Latency

- **Target:** At least 95% of task list and save requests finish within 500 ms with 20 concurrent authenticated staff sessions and 500 tasks per account.
- **Validation Method:** Run a staging load test through managed HTTPS ingress with synthetic data and the agreed concurrency. Measure elapsed request time for list, create, and edit separately; report p95 and errors so fast failures cannot be counted as successful saves. The request mix and run duration are TBD (ARC-OQ-005).

### ARD-OPS-002 — Database Recovery

- **Target:** Lose no more than 24 hours of saved changes and restore service within one business day of declaring the incident.
- **Validation Method:** Conduct a timed staging recovery drill with timestamped saved changes and confirmed deletions. Measure elapsed time from incident declaration to verified reopen and compare the recovered state with pre-incident commits. Include deletion replay and representative sign-in, list, and save checks in the recovery time. The business-hours calendar is TBD (ARC-OQ-005).

### ARD-OPS-003 — Delete Persistence and Backup Expiry

- **Target:** A successfully deleted task is absent from the live database and does not reappear after recovery; encrypted backups containing it are retained for no more than 7 days.
- **Validation Method:** Delete a seeded task after taking a backup, confirm live absence, restore the older backup in isolation, replay the ledger, and verify absence before opening access. Test an interrupted delete, a ledger write failure, and repeated replay. Inspect backup retention and available restore points to verify the expiry limit.

### ARD-OPS-004 — Session and Audit Lifecycle

- **Target:** Expire sessions after 30 minutes of inactivity or 8 hours absolute, whichever occurs first. Retain the agreed audit events for 90 days.
- **Validation Method:** Use controlled clocks to test requests immediately before and at expiry and verify fresh authentication is required afterward. Generate each audit event type in staging and verify sanitized records and the configured retention with expiry checks.

## 12. Observability

- **Logging:** Separate sanitized security audit events from operational logs. Operational logs include request correlation ID, route template, outcome, duration, and dependency or recovery failure category; do not emit a routine task mutation history.
- **Metrics:** Collect API latency, request volume, errors, service health, backup age and success, and failed deletion reconciliation without user or task labels. Use a non-sensitive readiness response.
- **Tracing:** Correlate ingress, API, database, and external dependency operations using platform-supported correlation IDs. Exclude payloads and bound query values.
- **Alerting:** Managed-platform alerts cover outages, API errors, and failed database backups; route them to the designated implementation owner during business hours. Configure and exercise alert routing in staging; thresholds and runbook details are TBD (ARC-OQ-005).
- **Sensitive Data Restrictions:** Exclude task content, raw search text, tokens, cookies, invitation and recovery links, raw callback query strings, request bodies, and database parameter values from telemetry.

## 13. Deployment Architecture

- **Environments:** Local development; separate staging with synthetic data and isolated identity, state, and database resources; production for the small staff pilot and broader rollout. Do not copy production task data into staging.
- **Deployment Model:** One managed application origin serves React and routes API and auth traffic to FastAPI. Route direct tracker and dashboard page requests through the tracker’s session-aware page entry so signed-out bookmarks resolve to the welcome screen, not the provider. PostgreSQL, identity, and independent operational state are managed dependencies. Recommend providers for business approval before provisioning staging. Pilot first, verify account isolation and daily workflows, then invite remaining staff.
- **Configuration Management:** Environment-specific origins, callback URLs, connection settings, and retention policies; inject secrets through the managed platform. Provider product and region details are TBD (ARC-OQ-001).
- **Rollback:** Not in scope for now
- **Infrastructure as Code:** Not in scope for now

## 14. Testing Architecture

Required test levels:

- **Unit tests** — Title validation, task defaults, status transitions, case-insensitive title matching, full-list counts, and local-date overdue boundaries.
- **Integration tests** — Owner-scoped PostgreSQL operations, session expiry, identity callbacks, interrupted writes, backup restore, and durable delete reconciliation.
- **Contract tests** — Auth and task response shapes, mutation validation, error mapping, and no distinction between foreign and missing task IDs.
- **End-to-end tests** — Invitation, sign-in, cross-device persistence, empty and no-match dashboard states, create/edit failure handling, status changes, confirmed and canceled deletion, and stable counts under search and filter. Verify that signed-out tracker entry and direct dashboard bookmarks show the welcome screen without task data or automatic provider navigation; **Sign in** opens the provider’s login page and successful sign-in opens the private dashboard. Verify that an unsuccessful provider return shows a brief message on the welcome screen and selecting **Sign in** again opens a fresh provider login. Verify cross-device persistence by signing in from the welcome screen on the second device and checking for the saved task.
- **Security tests** — Signed-out rejection, two-account isolation for lists and direct IDs, CSRF checks, session invalidation, and sensitive-data redaction.
- **Performance tests, where applicable** — Staging load test defined in ARD-OPS-001.

Minimum quality expectations:

- **Coverage Threshold:** Enforced by BuildIQ's build checks
- **Blocking Security Severity:** Enforced by BuildIQ's build checks
- **Required Build/Lint Checks:** Enforced by BuildIQ's build checks

## 15. Architecture Constraints

- **ARC-CON-001** — The implementation must follow the mandated technology stack in Section 5: React for the frontend and FastAPI for the backend.
- **ARC-CON-002** — Deliver one application specification and only FEAT-001. No shared lists, other-account task access, task import, or source-tool integrations.
- **ARC-CON-003** — Treat task content as confidential business information. Staff must not enter regulated data or credentials. No additional regulatory requirement has been identified.
- **ARC-CON-004** — Confirmed deletion has no staff-facing restore. Deleted content must leave the live database on successful deletion; encrypted backup copies may remain no more than 7 days.
- **ARC-CON-005** — Use managed hosting, managed PostgreSQL, and managed invitation-only identity. Keep staging isolated from production and deploy the pilot in production.
- **ARC-CON-006** — No fixed launch date, budget cap, or existing platform requirement has been identified.

## 16. Risks and Trade-offs

| ID | Risk/Trade-off | Impact | Mitigation |
|---|---|---|---|
| ARC-RISK-001 | Missing owner predicate on a list or mutation | Cross-account disclosure or unauthorized changes | Centralize owner-scoped persistence and verify signed-out and cross-account behavior before broader rollout. |
| ARC-RISK-002 | Restoring an old backup or losing deletion markers | Confirmed deletions could reappear | Keep the ledger outside the task restore boundary, verify its durability, reconcile in isolation, and block reopening until checks pass. |
| ARC-RISK-003 | Provider cannot enforce invitation eligibility, fresh authentication, audit retention, or required backup expiry | Provider choice could invalidate security or retention decisions | Verify the capabilities before approving providers and exercise the selected services in staging. |
| ARC-RISK-004 | Growing task lists increase transfer size and dashboard work | Load may exceed the agreed small-business test envelope | Measure request latency and payload size; revisit server-side filtering and aggregates if actual usage warrants it. |
| ARC-RISK-005 | Business-hours alert ownership or a provider outage delays investigation | Sign-in, task access, or recovery may be delayed | Test routing, document provider escalation, and rehearse database recovery against the agreed targets. |

## 17. Open Architecture Questions

| ID | Question | Owner | Status | Decision/Due Date |
|---|---|---|---|---|
| ARC-OQ-001 | TBD: select and approve providers, regions, the supported PostgreSQL version, audit destination and event integration, and operational-state and secret-store configuration. Verify invitation, recovery, fresh authentication, backup expiry, and independent ledger durability. | Implementation owner recommends; business approves | Open | Before staging provisioning |
| ARC-OQ-002 | TBD: map components to repository areas and finalize the proposed API and dashboard projection contracts. A complete owner-scoped list with client-side projections is the current design (assumption). | Implementation owner | Open | Before feature implementation |
| ARC-OQ-003 | TBD: define account offboarding, session revocation on departure, and retention for identity records and live tasks of departed staff. No automatic retention policy is assumed for live tasks. | Business administrator and implementation owner | Open | Before production pilot |
| ARC-OQ-004 | TBD: confirm deletion-ledger expiry and restore coordination, including how to protect markers while a restore is in progress and prove reconciliation before reopening. The durable-intent protocol is the current design (assumption). | Implementation owner | Open | Before staging restore drill |
| ARC-OQ-005 | TBD: define staging load-test request mix and duration, alert thresholds and escalation details, and the business-hours calendar used for recovery measurement. | Implementation owner with business confirmation of support hours | Open | Before staging performance and recovery validation |

## 18. Feature Mapping

| Feature | Relevant Components | Decision IDs | Interface IDs | Security IDs |
|---|---|---|---|---|
| FEAT-001 — Private Task Management | COMP-001, COMP-002, COMP-003, COMP-004, COMP-005 | ARD-DEC-001, ARD-DEC-002, ARD-DEC-003, ARD-DEC-004, ARD-DEC-005, ARD-DEC-006 | ARD-API-001, ARD-API-002 | ARD-SEC-001, ARD-SEC-002, ARD-SEC-003 |
