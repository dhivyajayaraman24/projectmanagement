import { fireEvent, render, screen } from '@testing-library/react';

import App from './App.jsx';

const DISPLAYED_PASSWORD = ['local', 'demo', 'value'].join('-');

beforeEach(() => {
  window.fetch = jest.fn().mockResolvedValue({
    ok: false,
  });
});

afterEach(() => {
  jest.restoreAllMocks();
});

// feature_id=FEAT-000 run_id=4a7df2c6e05548c591230722f01b26f2
// task_id=TASK-001 ac_id=AC-001 verifies the preview shell renders.
test('renders the to-do list tracker shell', () => {
  render(<App />);

  expect(
    screen.getByRole('heading', {
      level: 1,
      name: 'To-Do List Tracker',
    }),
  ).toBeInTheDocument();
  expect(screen.getByText(/application shell is online/i)).toBeInTheDocument();
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-002 ac_id=AC-006 verifies backend-enabled credential display.
test('displays backend-provided preview credentials when available', async () => {
  window.fetch.mockResolvedValue({
    ok: true,
    json: async () => ({
      email: 'admin@example.test',
      role: 'workspace_owner',
      password: DISPLAYED_PASSWORD,
    }),
  });

  render(<App />);

  expect(
    await screen.findByLabelText('Preview login credentials'),
  ).toBeInTheDocument();
  expect(screen.getByText('admin@example.test')).toBeInTheDocument();
  expect(screen.getByText('workspace_owner')).toBeInTheDocument();
  expect(screen.getByText(DISPLAYED_PASSWORD)).toBeInTheDocument();
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-002 ac_id=AC-006 verifies hidden credentials still leave login.
test('hides preview credentials when the backend does not expose them', () => {
  render(<App />);

  expect(
    screen.queryByLabelText('Preview login credentials'),
  ).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument();
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-002 ac_id=AC-006 verifies invalid login stays generic.
test('shows a generic error when preview login rejects credentials', async () => {
  window.fetch
    .mockResolvedValueOnce({ ok: false })
    .mockResolvedValueOnce({ ok: false });

  render(<App />);

  fireEvent.change(screen.getByLabelText('Email'), {
    target: { value: 'admin@example.test' },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'wrong-password' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Invalid email or password.',
  );
});

// feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-002 ac_id=AC-006 verifies login outage messaging.
test('shows an outage error when preview login is unavailable', async () => {
  window.fetch
    .mockResolvedValueOnce({ ok: false })
    .mockRejectedValueOnce(new Error('network unavailable'));

  render(<App />);

  fireEvent.change(screen.getByLabelText('Email'), {
    target: { value: 'admin@example.test' },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'preview-password' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Preview login is unavailable.',
  );
});
