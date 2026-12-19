import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import App from './App.jsx';

function mockSession(body) {
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => body,
  });
}

beforeEach(() => {
  globalThis.__BUILDIQ_PREVIEW_MODE__ = '';
  window.fetch = jest.fn();
});

afterEach(() => {
  jest.restoreAllMocks();
  delete globalThis.__BUILDIQ_PREVIEW_MODE__;
  window.history.replaceState({}, '', '/');
});

// feature_id=REQ-001 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-011 verifies entry resolves session only.
test('resolves signed-out entry through the relative session endpoint', async () => {
  mockSession({
    authenticated: false,
    preview_available: true,
  });

  render(<App />);

  expect(
    await screen.findByRole('heading', {
      name: 'Welcome to To-Do List Tracker',
    }),
  ).toBeInTheDocument();
  expect(window.fetch).toHaveBeenCalledTimes(1);
  expect(window.fetch).toHaveBeenCalledWith('/api/session', {
    cache: 'no-store',
    credentials: 'same-origin',
    signal: expect.any(Object),
  });
  expect(window.fetch).not.toHaveBeenCalledWith('/auth/login');
  expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute(
    'href',
    '/auth/login',
  );
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-012 verifies preview login uses relative APIs.
test('opens preview login only in explicit preview mode', async () => {
  globalThis.__BUILDIQ_PREVIEW_MODE__ = 'local';
  mockSession({
    authenticated: false,
    preview_available: true,
  });
  window.fetch.mockResolvedValueOnce({
    ok: false,
  });

  render(<App />);
  fireEvent.click(await screen.findByRole('link', { name: 'Sign in' }));

  expect(await screen.findByRole('heading', { name: 'Preview sign in' }))
    .toBeInTheDocument();
  await waitFor(() => {
    expect(window.fetch).toHaveBeenCalledWith(
      '/api/preview/login-credentials',
      {
        cache: 'no-store',
        credentials: 'same-origin',
        signal: expect.any(Object),
      },
    );
  });
  expect(
    screen.queryByLabelText('Preview login credentials'),
  ).not.toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Preview sign in' }))
    .toHaveFocus();
});

// feature_id=REQ-001 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-011 verifies incomplete returns show retry state.
test('shows incomplete sign-in return without starting provider login', async () => {
  window.history.replaceState({}, '', '/?signin=incomplete');
  mockSession({
    authenticated: false,
    sign_in_outcome: 'incomplete',
    preview_available: true,
  });

  render(<App />);

  expect(
    await screen.findByRole('alert'),
  ).toHaveTextContent("Sign-in didn't complete. Please try again.");
  expect(window.fetch).toHaveBeenCalledWith('/api/session?signin=incomplete', {
    cache: 'no-store',
    credentials: 'same-origin',
    signal: expect.any(Object),
  });
  expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute(
    'href',
    '/auth/login',
  );
});

test('renders signed-in shell actions and clears owner state on sign out', async () => {
  mockSession({
    authenticated: true,
    display_name: 'Task Owner',
    csrf_proof: 'csrf-proof',
  });
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => [],
  });

  render(<App />);

  expect(
    await screen.findByRole('heading', { name: 'Task dashboard' }),
  ).toBeInTheDocument();
  expect(screen.getByText('Task Owner')).toBeInTheDocument();

  const logoutForm = screen.getByRole('button', { name: 'Sign out' })
    .closest('form');
  fireEvent.submit(logoutForm);

  await waitFor(() => {
    expect(
      screen.getByRole('heading', { name: 'Welcome to To-Do List Tracker' }),
    ).toHaveFocus();
  });
});

test('clears preview form values on cancel', async () => {
  globalThis.__BUILDIQ_PREVIEW_MODE__ = 'local';
  mockSession({
    authenticated: false,
    preview_available: true,
  });
  window.fetch.mockResolvedValueOnce({
    ok: false,
  });

  render(<App />);
  fireEvent.click(await screen.findByRole('link', { name: 'Sign in' }));
  await screen.findByRole('heading', { name: 'Preview sign in' });
  fireEvent.change(screen.getByLabelText('Email'), {
    target: { value: 'admin@example.test' },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'local-demo-value' },
  });

  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
  fireEvent.click(screen.getByRole('link', { name: 'Sign in' }));

  expect(await screen.findByLabelText('Email')).toHaveValue('');
  expect(screen.getByLabelText('Password')).toHaveValue('');
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-012 verifies credential hints require backend data.
test('shows preview credential hint only when backend returns it', async () => {
  globalThis.__BUILDIQ_PREVIEW_MODE__ = 'local';
  mockSession({
    authenticated: false,
    preview_available: true,
  });
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({
      email: 'admin@example.test',
      role: 'preview_admin',
      password: 'local-preview-password',
    }),
  });

  render(<App />);
  fireEvent.click(await screen.findByRole('link', { name: 'Sign in' }));

  expect(
    await screen.findByLabelText('Preview login credentials'),
  ).toBeInTheDocument();
  expect(screen.getByText('admin@example.test')).toBeInTheDocument();
  expect(screen.getByText('local-preview-password')).toBeInTheDocument();
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-005 ac_id=AC-012 verifies preview submit contract.
test('submits preview login to the relative preview endpoint', async () => {
  globalThis.__BUILDIQ_PREVIEW_MODE__ = 'local';
  mockSession({
    authenticated: false,
    preview_available: true,
  });
  window.fetch
    .mockResolvedValueOnce({ ok: false })
    .mockResolvedValueOnce({
      ok: false,
    });

  render(<App />);
  fireEvent.click(await screen.findByRole('link', { name: 'Sign in' }));
  await screen.findByRole('heading', { name: 'Preview sign in' });

  fireEvent.change(screen.getByLabelText('Email'), {
    target: { value: 'admin@example.test' },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'wrong-password' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

  await waitFor(() => {
    expect(window.fetch).toHaveBeenCalledWith('/api/preview/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'same-origin',
      body: JSON.stringify({
        email: 'admin@example.test',
        password: 'wrong-password',
      }),
    });
  });
});
