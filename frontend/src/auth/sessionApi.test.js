import {
  getPreviewCredentials,
  getSession,
  submitLogout,
  submitPreviewLogin,
} from './sessionApi.js';

beforeEach(() => {
  window.fetch = jest.fn();
});

afterEach(() => {
  jest.restoreAllMocks();
});

// feature_id=REQ-001 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-011 verifies relative session resolution.
test('getSession resolves through the relative session endpoint', async () => {
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({ authenticated: false }),
  });

  await expect(getSession()).resolves.toEqual({ authenticated: false });

  expect(window.fetch).toHaveBeenCalledWith('/api/session', {
    cache: 'no-store',
    credentials: 'same-origin',
    signal: undefined,
  });
});

// feature_id=REQ-001 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-011 verifies sanitized incomplete return state.
test('getSession appends sanitized sign-in outcome', async () => {
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({
      authenticated: false,
      sign_in_outcome: 'incomplete',
    }),
  });

  await expect(getSession({ signInOutcome: 'incomplete' })).resolves.toEqual({
    authenticated: false,
    sign_in_outcome: 'incomplete',
  });

  expect(window.fetch).toHaveBeenCalledWith('/api/session?signin=incomplete', {
    cache: 'no-store',
    credentials: 'same-origin',
    signal: undefined,
  });
});

test('getSession returns signed-out state for unauthorized responses', async () => {
  window.fetch.mockResolvedValueOnce({
    ok: false,
    status: 401,
  });

  await expect(getSession()).resolves.toEqual({
    authenticated: false,
    unauthorized: true,
  });
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-012 verifies preview credential hint contract.
test('getPreviewCredentials returns backend hint only for successful responses', async () => {
  window.fetch
    .mockResolvedValueOnce({ ok: false })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        email: 'admin@example.test',
        password: 'local-demo-value',
      }),
    });

  await expect(getPreviewCredentials()).resolves.toBeNull();
  await expect(getPreviewCredentials()).resolves.toEqual({
    email: 'admin@example.test',
    password: 'local-demo-value',
  });
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-012 verifies preview login POST contract.
test('submitPreviewLogin posts credentials to the relative preview endpoint', async () => {
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({ redirectTo: '/dashboard' }),
  });

  await expect(submitPreviewLogin({
    email: 'admin@example.test',
    password: 'local-demo-value',
  })).resolves.toEqual({ redirectTo: '/dashboard' });

  expect(window.fetch).toHaveBeenCalledWith('/api/preview/login', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'same-origin',
    body: JSON.stringify({
      email: 'admin@example.test',
      password: 'local-demo-value',
    }),
  });
});

test('submitLogout sends same-origin form data with csrf proof', async () => {
  window.fetch.mockResolvedValueOnce({
    ok: true,
    status: 303,
  });

  await submitLogout('csrf-proof');

  expect(window.fetch).toHaveBeenCalledWith('/auth/logout', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
      'x-csrf-proof': 'csrf-proof',
    },
    credentials: 'same-origin',
    body: expect.any(URLSearchParams),
  });
  expect(window.fetch.mock.calls[0][1].body.toString()).toBe(
    'csrf_proof=csrf-proof',
  );
});
