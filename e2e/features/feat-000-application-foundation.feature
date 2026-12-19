Feature: FEAT-000 Application Foundation
  The application preview exposes a health check so operators can confirm the service is ready.

  @FEAT-000 @FAC-001
  Scenario: Preview health check reports the application is ready
    Given the application preview is running
    When a client requests /api/health
    Then the response status is 200
    And the response body reports status ok
