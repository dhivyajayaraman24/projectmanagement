Feature: FEAT-001 Private Task Management
  Invited staff manage a private task list that persists across sessions and devices.

  @FEAT-001 @FAC-001
  Scenario: Signed-out visitors see welcome from tracker entry points
    Given a signed-out visitor opens the tracker entry page
    Then the welcome screen shows Sign in
    And no private task data is shown
    And the managed provider is not opened automatically
    When the signed-out visitor opens a saved dashboard bookmark
    Then the welcome screen still shows Sign in
    And no private task data is shown
    And the managed provider is not opened automatically

  @FEAT-001 @FAC-002
  Scenario: Invited staff enroll with the provider and sign in from welcome
    Given an invited staff member has a pending business invitation in the provider test setup
    When the staff member accepts the invitation and enrolls with the managed provider
    And the staff member selects Sign in from the tracker welcome screen
    And the managed provider completes sign-in for that staff member
    Then the staff member lands on their private dashboard
    And only that staff member's task list is shown

  @FEAT-001 @FAC-003
  Scenario: Unsuccessful provider return keeps the visitor on welcome for retry
    Given a signed-out visitor is on the tracker welcome screen
    When the managed provider returns without completing sign-in
    Then the welcome screen says "Sign-in didn't complete. Please try again."
    And Sign in is available again
    When the visitor selects Sign in again
    Then a fresh managed provider sign-in attempt opens

  @FEAT-001 @FAC-004
  Scenario: A saved task follows the same staff member to another device
    Given an invited staff member is signed in on a work laptop
    When the staff member saves a task named Prepare opening checklist
    And the same staff member opens the tracker welcome screen on a phone
    And the staff member signs in through the managed provider
    Then the private dashboard on the phone shows Prepare opening checklist
    And no other staff member's tasks are shown

  @FEAT-001 @FAC-005
  Scenario: Initial dashboard shows mixed tasks and empty accounts clearly
    Given a staff member has both Pending and Completed tasks
    When the staff member opens the dashboard
    Then All is selected with no search applied
    And the list shows the Pending and Completed tasks
    And each task shows title, status, priority, and any due date
    When the staff member opens the task with a saved description
    Then the saved description is shown
    Given a newly invited staff member has no tasks
    When the newly invited staff member opens the dashboard
    Then the dashboard shows No tasks yet
    And Add task is available

  @FEAT-001 @FAC-006
  Scenario: Creating tasks applies defaults, preserves details, and rejects blank titles
    Given a signed-in staff member is adding a task
    When the staff member saves a task with only the title Call supplier
    Then the new task is Pending
    And the new task has Medium priority
    And the new task has no description or due date
    When the staff member saves a task with a title, description, due date, and High priority
    And the staff member reopens that task
    Then the saved description, due date, and High priority are still shown
    When the staff member tries to save a task with an empty title
    Then the title is identified as required
    And no new task is added
    When the staff member tries to save a task with only whitespace for the title
    Then the title is identified as required
    And no new task is added

  @FEAT-001 @FAC-007
  Scenario: Failed saves keep entered values without pretending they were saved
    Given a signed-in staff member has entered a new task title Repair counter display
    And saving new tasks is temporarily unavailable
    When the staff member tries to save the new task
    Then a save error is shown
    And Repair counter display remains in the form for retry
    And Repair counter display is not shown as a saved task
    Given the staff member is editing an existing task
    And saving edits is temporarily unavailable
    When the staff member tries to save revised task details
    Then an edit error is shown
    And the revised details remain in the form for retry
    And the dashboard still shows the previously saved task details

  @FEAT-001 @FAC-008
  Scenario: Editing updates the same task and protects the saved title
    Given a signed-in staff member has an existing editable task
    When the staff member changes the title, description, due date, and priority
    And the staff member saves the task
    Then the updated task appears without a duplicate
    When the staff member reloads the dashboard and reopens the task
    Then the updated values are still shown
    When the staff member clears the description and due date
    And the staff member saves the task
    Then the task reopens with no description or due date
    When the staff member tries to save the task with a blank title
    Then the title is identified as required
    And the previously saved task title remains intact

  @FEAT-001 @FAC-009
  Scenario: Deletion requires confirmation and stays deleted after reload
    Given a signed-in staff member has a task ready for deletion
    When the staff member starts deleting the task
    And the staff member cancels deletion
    Then the task remains in the list
    And the task counts are unchanged
    When the staff member starts deleting the task again
    And the staff member confirms deletion
    Then the task is removed from the list
    And the task counts decrease for the removed task
    When the staff member reloads the dashboard
    Then the deleted task does not return

  @FEAT-001 @FAC-010
  Scenario: Staff complete and reopen a task with persistent counts
    Given a signed-in staff member has a Pending task
    When the staff member marks the task Completed
    Then the task moves from Pending to Completed
    And Pending decreases by one
    And Completed increases by one
    And Total is unchanged
    When the staff member moves the task back to Pending
    Then the task moves from Completed to Pending
    And Pending increases by one
    And Completed decreases by one
    And Total is unchanged
    When the staff member reloads the dashboard
    Then the task is still Pending

  @FEAT-001 @FAC-011
  Scenario: Status filters and title search combine predictably
    Given a signed-in staff member has Pending and Completed tasks
    When the staff member selects All
    Then both Pending and Completed tasks are shown
    When the staff member selects Pending
    Then only Pending tasks are shown
    When the staff member selects Completed
    Then only Completed tasks are shown
    When the staff member selects All and searches for STOCK
    Then Restock supplies is shown
    And the task with stock only in its description is not shown
    When the staff member selects Completed while searching for STOCK
    Then the matching Pending task is not shown
    When the staff member searches for a title that no task has
    Then No matching tasks is shown
    When the staff member clears the search
    Then the results allowed by the selected status filter return

  @FEAT-001 @FAC-012
  Scenario: Whole-list counts include overdue boundaries across local dates
    Given the staff member's local date is March 10, 2026
    And the staff member has a Pending task due yesterday
    And the staff member has a Pending task due today
    And the staff member has a Pending task with no due date
    And the staff member has a Completed task due yesterday
    When the staff member opens the dashboard
    Then Total is 4
    And Pending is 3
    And Completed is 1
    And Overdue is 1
    When the staff member changes the status filter
    And the staff member searches for a title that no task has
    Then Total is still 4
    And Pending is still 3
    And Completed is still 1
    And Overdue is still 1
    When the staff member views the same list on March 11, 2026
    Then the still-Pending task due March 10, 2026 counts as overdue
    When the staff member completes that task
    Then Overdue decreases by one

  @FEAT-001 @FAC-013
  Scenario: Preview sign-in, sign-out, and credential display flag
    Given the app is running in preview with a seeded staff account
    And preview credential display is enabled
    When the staff member opens preview sign-in
    Then the configured credential hints are shown without revealing bootstrap secrets
    When the staff member signs in with the seeded staff account
    Then the private dashboard is shown
    When the staff member signs out
    Then the welcome screen is shown
    Given preview credential display is disabled
    When the staff member opens preview sign-in
    Then configured credential hints are not shown
