# Product Requirements Document (PRD)

## Document Metadata

- **Product/Application:** To-Do List Tracker
- **Version:** 1.1

---

## 1. Executive Summary

To-Do List Tracker gives small-business staff one private place to manage daily work now scattered across notes, messages, and spreadsheets. Staff sign in to the same list across devices, manage tasks from a single dashboard, and see what is pending, completed, or overdue. This release consists of one product specification and one feature: Private Task Management.

## 2. Problem Statement

Staff keep tasks in several places and must check multiple sources to see what still needs attention. The tracker gives them a single place to record and review active work. A pre-launch survey will establish where staff currently manage their daily tasks; no baseline has been measured yet.

## 3. Product Vision

A staff member can open one simple, modern dashboard at the start of the day, find the tasks that need attention, and keep the list current without switching between tools.

## 4. Goals and Success Measures

### 4.1 Goals

- Make the tracker the primary place staff manage their daily tasks.
- Let staff find, update, and review their own work from one dashboard across devices.

### 4.2 Success Measures

| ID | Measure | Baseline | Target | Measurement Method |
|---|---|---:|---:|---|
| KPI-001 | Share of staff who name the tracker as their main place for daily tasks | TBD (OQ-001) | At least 70% in the first month | Ask staff before launch and again in the first month where they primarily manage daily tasks. Record response coverage alongside the result. |

## 5. Scope

### 5.1 In Scope

- **FEAT-001 — Private Task Management:** Business-invited staff accounts and sign-in from a tracker welcome screen, a private dashboard accessible across devices, task creation and editing, confirmed deletion, status changes, title search, status filters, and task counts.
- A small-group pilot followed by rollout to the remaining staff. Staff manually add the tasks they still need.

### 5.2 Out of Scope

- Shared or team task lists and access to another staff member’s tasks.
- Task imports and integrations with existing notes, messaging, or spreadsheet tools.
- Recovering tasks after confirmed deletion.

## 6. Personas and Users

### PERSONA-001 — Staff Member

- **Description:** An invited small-business staff member who manages a private list of daily tasks.
- **Primary Need:** Find and update their tasks across devices and see which need attention.
- **Key Pain Point:** Tasks are spread across notes, messages, and spreadsheets.

## 7. Assumptions and Dependencies

### Assumptions

- ASM-001 — New tasks start as Pending, and the dashboard opens on All with no search applied (assumption).
- ASM-002 — The dashboard uses the viewing device’s local time zone to determine the current date. The same date-only task can therefore become overdue at different times when viewed from different time zones (assumption).
- ASM-003 — When a task cannot be saved, the app shows an error and keeps the entered values available for retry (assumption).
- ASM-004 — The first-month measurement window starts when invitations go out to the broader staff group after the pilot (assumption).

### Dependencies

- DEP-001 — Staff need a way to accept a business invitation and sign in to an individual account.
- DEP-002 — Saved tasks must persist across sessions and devices for the same account.
- DEP-003 — The business needs to run the pre-launch and first-month surveys to measure adoption.

## 8. Functional Requirements

### PRD-FR-001 — Invitation and Sign-In

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall let business-invited staff create individual accounts and sign in to access their private task lists across devices. The tracker shall show signed-out visitors a welcome screen with a **Sign in** button that opens the managed provider’s login page. A signed-out visitor who opens a dashboard bookmark shall see the welcome screen rather than being sent directly to the provider. If the provider returns a visitor without signing them in, the tracker shall show the welcome screen with a brief message and the **Sign in** button so they can try again.

**Business Rationale**

Staff need one persistent list rather than a separate copy on each device.

**Acceptance Criteria**

1. An invited staff member can accept the invitation, create an account, and sign in to their dashboard.
2. After saving a task on one device, the staff member can sign in on a second device and see the same saved task on the dashboard.
3. A signed-out visitor who opens the tracker or a dashboard bookmark sees the welcome screen and a **Sign in** button. No dashboard task data is displayed, and the provider’s login page does not open automatically.
4. Selecting **Sign in** on the welcome screen opens the managed provider’s login page. After successfully signing in there, an invited staff member lands on their private dashboard.
5. If the provider returns a visitor without signing them in, the welcome screen displays a brief message indicating that sign-in did not complete. Selecting **Sign in** again opens the provider’s login page for another attempt.

---

### PRD-FR-002 — Create a Task

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall let staff create a task with a required title, optional description, optional date-only due date, and a priority of Low, Medium, or High. Priority defaults to Medium; status defaults to Pending (ASM-001).

**Acceptance Criteria**

1. Saving with only a title adds a Pending task with Medium priority and no description or due date.
2. Saving with a description, due date, and selected priority preserves those values when the task is reopened.
3. An empty or whitespace-only title does not create a task, and the form identifies the title as required.
4. If saving fails, the dashboard does not show the task as saved, and the form shows an error without clearing the entered values (ASM-003).

### PRD-FR-003 — View Tasks on the Dashboard

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall display the staff member’s tasks on a dashboard and show each task’s title, status, priority, and due date if set. The description, if set, shall be available when opening the task. The dashboard shall initially show All tasks with no search applied (ASM-001).

**Acceptance Criteria**

1. When the list contains a Pending task and a Completed task, both are visible on the initial dashboard. Each shows its title, status, and priority; a set due date is visible, and opening a task reveals its saved description.
2. A new account with no tasks shows an empty list and a clear way to add a task.

### PRD-FR-004 — Edit and Delete Tasks

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall let staff edit the title, description, due date, and priority of their own tasks, and shall permanently delete a task only after staff confirm the action.

**Acceptance Criteria**

1. Saving changes updates the existing task without creating a duplicate. The revised values remain after reloading, and previously set optional fields can be cleared.
2. Saving an edit with a blank title is rejected and leaves the previously saved task intact.
3. Canceling deletion leaves the task unchanged. Confirming deletion removes it from the list and counts, and reopening the dashboard does not restore it.

### PRD-FR-005 — Change Task Status

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall let staff change a task’s status from Pending to Completed and from Completed back to Pending.

**Acceptance Criteria**

1. Marking a Pending task as Completed moves it from the Pending view to the Completed view and updates both counts without changing Total.
2. Moving the task back to Pending reverses the view and count changes. The new status persists after reloading.

### PRD-FR-006 — Filter and Search Tasks

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall filter tasks by All, Pending, or Completed and support case-insensitive substring search on titles. When both controls are active, the dashboard shall show only tasks that match both.

**Acceptance Criteria**

1. Given Pending and Completed tasks, All shows both statuses and each status filter shows only its corresponding tasks.
2. Searching for `stock` matches `Restock supplies` but not a task that contains `stock` only in its description. With Completed selected, a matching Pending task does not appear.
3. When no tasks match, the dashboard indicates that there are no matches. Clearing the search restores the tasks allowed by the selected filter.

### PRD-FR-007 — Show Task Counts

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall show Total, Pending, Completed, and Overdue counts for the entire private list regardless of the active filter or search. A task is overdue only if it is Pending, has a due date, and that date precedes the staff member’s current local date (ASM-002). Overdue tasks remain part of the Pending count.

**Acceptance Criteria**

1. Given a Pending task due yesterday, a Pending task due today, a Pending task with no due date, and a Completed task due yesterday, the dashboard shows Total 4, Pending 3, Completed 1, and Overdue 1.
2. Changing the status filter or searching for a title that matches nothing leaves all four counts unchanged.
3. A Pending task due today does not count as overdue on its due date. The next time the dashboard is viewed after local midnight, it counts as overdue if still Pending. Completing it removes it from Overdue.

## 9. Non-Functional Requirements

### PRD-NFR-001 — Private Task Access

- **Category:** Privacy
- **Priority:** Must

**Requirement**

The system shall enforce task ownership for all task reads and changes, including dashboard listings, search results, and counts.

**Acceptance Criteria**

1. In a test with two accounts, each account sees only its own tasks in list and search results, and its counts exclude the other account’s tasks.
2. A signed-out visitor cannot read or change task data. A signed-in staff member cannot read, edit, complete, or delete another account’s task, even with its direct link or identifier.

## 10. User Journeys

### JOURNEY-001 — Start a Private Task List

1. Accept the business invitation, create an account, and sign in.
2. Manually add an active task from existing notes, with a due date and priority if needed.
3. On another device, select **Sign in** on the tracker welcome screen, sign in through the managed provider, and find the saved task on the private dashboard.

**Related Requirements:** PRD-FR-001, PRD-FR-002, PRD-FR-003, PRD-NFR-001

### JOURNEY-002 — Review and Update Daily Work

1. Review the dashboard counts, select Pending, and search for part of a task title.
2. Open the matching task and edit its details or mark it Completed. If the task is no longer needed, delete it and confirm.
3. See the list and counts reflect the saved changes. Search and filter narrow the list without changing the counts.

**Related Requirements:** PRD-FR-003, PRD-FR-004, PRD-FR-005, PRD-FR-006, PRD-FR-007

## 11. Feature Breakdown

### FEAT-001 — Private Task Management

- **Summary:** An invitation-only, cross-device dashboard for staff to create, find, update, and track their own daily tasks.
- **Priority:** Must
- **Related Requirements:** PRD-FR-001, PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-FR-005, PRD-FR-006, PRD-FR-007, PRD-NFR-001

## 12. Constraints

- CON-001 — Deliver one product specification with one feature for a small business.
- CON-002 — No fixed launch date, budget cap, or platform requirement has been identified.

## 13. Risks

| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| RISK-001 | Staff continue splitting their tasks between the tracker and existing tools. | High (assumption) | Medium (assumption) | Use the pilot to identify why staff keep tasks elsewhere, and ask staff to transfer only tasks they still need. |
| RISK-002 | Incorrect ownership checks expose private task data. | High (assumption) | TBD (OQ-004) | Verify isolation between accounts before inviting the broader staff group. |

## 14. Open Questions

| ID | Question | Owner | Status | Decision/Due Date |
|---|---|---|---|---|
| OQ-001 | What does the pre-launch survey show, and how will nonresponses be handled when reporting the adoption rate? | Business | Open | Before pilot invitations |
| OQ-002 | Who sends invitations, and how will staff recover account access? | Business | Open | Before pilot invitations |
| OQ-003 | Who joins the pilot, what feedback is required before broader rollout, and who handles staff support? | Business | Open | Before pilot invitations |
| OQ-004 | What is the likelihood of unintended cross-account access after the access-control design and verification are reviewed? | Implementation owner | Open | Before broader rollout |

## 15. Release and Rollout Considerations

- **Target Release:** Initial release; no fixed launch date.
- **Rollout Approach:** Invite a small pilot group before inviting the rest of the staff. Use the pilot to check invitation, cross-device access, privacy, and the daily task workflow.
- **Migration Considerations:** Staff manually enter the tasks they still need from notes, messages, or spreadsheets. No imports or integrations at launch.
- **Training/Support Considerations:** Cover sign-in, adding the first task, and interpreting overdue counts in pilot onboarding (assumption). Support ownership is open (OQ-003).

## 16. Definition of Product Success

The product is successful when:

- At least 70% of staff name the tracker as their main place for daily tasks in the first-month survey, with the result reported alongside the pre-launch baseline.
- All Must-priority requirements are accepted.
- Required quality, security, and compliance outcomes are evidenced, including verification that staff cannot access another account’s tasks.