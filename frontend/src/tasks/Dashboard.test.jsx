import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import Dashboard from './Dashboard.jsx';

function mockTasks(tasks) {
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => tasks,
  });
}

beforeEach(() => {
  window.fetch = jest.fn();
});

afterEach(() => {
  jest.useRealTimers();
  jest.restoreAllMocks();
});

// feature_id=REQ-003 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-006 ac_id=AC-013 verifies relative snapshot fetch, rows and counts.
test('loads the owner task snapshot from the relative task endpoint', async () => {
  mockTasks([
    {
      id: '1',
      title: 'Send report',
      due_date: '2027-01-01',
      priority: 'High',
      status: 'Pending',
    },
    {
      id: '2',
      title: 'Close month',
      due_date: null,
      priority: 'Medium',
      status: 'Completed',
    },
  ]);

  render(<Dashboard displayName="Task Owner" />);

  expect(await screen.findByRole('button', { name: 'Send report' }))
    .toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Total: 2' })).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Pending: 1' })).toBeInTheDocument();
  expect(window.fetch).toHaveBeenCalledWith('/api/v1/tasks', {
    cache: 'no-store',
    credentials: 'same-origin',
    signal: expect.any(Object),
  });
});

// feature_id=REQ-007 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-006 ac_id=AC-014 verifies narrowed no-match differs from empty default.
test('distinguishes empty default tasks from narrowed no-match results', async () => {
  mockTasks([]);

  render(<Dashboard displayName="Task Owner" />);

  expect(await screen.findByRole('heading', { name: 'No tasks yet' }))
    .toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Add task' })).toBeInTheDocument();
  expect(screen.queryByText('No matching tasks')).not.toBeInTheDocument();

  fireEvent.change(screen.getByLabelText('Search tasks'), {
    target: { value: 'budget' },
  });

  expect(screen.getByRole('heading', { name: 'No matching tasks' }))
    .toBeInTheDocument();
  expect(screen.getByText(
    'Clear or change the search or status filter to widen the list.',
  )).toBeInTheDocument();
});

// feature_id=REQ-007 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-006 ac_id=AC-014 verifies status and title filters intersect.
test('intersects status filtering with title search while keeping counts stable', async () => {
  mockTasks([
    {
      id: '1',
      title: 'Send report',
      due_date: '2027-01-01',
      priority: 'High',
      status: 'Pending',
    },
    {
      id: '2',
      title: 'Archive report',
      due_date: '2027-01-01',
      priority: 'Low',
      status: 'Completed',
    },
  ]);

  render(<Dashboard displayName="Task Owner" />);

  await screen.findByRole('button', { name: 'Send report' });
  fireEvent.click(screen.getByRole('button', { name: 'Pending' }));
  fireEvent.change(screen.getByLabelText('Search tasks'), {
    target: { value: 'archive' },
  });

  expect(screen.getByRole('article', { name: 'Total: 2' })).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Pending: 1' })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'No matching tasks' }))
    .toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Archive report' }))
    .not.toBeInTheDocument();
});

// feature_id=REQ-006 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-006 ac_id=AC-015 verifies overdue refreshes across local midnight revisit.
test('refreshes overdue badge and count when revisiting after local midnight', async () => {
  jest.useFakeTimers();
  jest.setSystemTime(new Date(2027, 0, 1, 23, 55, 0));
  mockTasks([
    {
      id: '1',
      title: 'Due today',
      due_date: '2027-01-01',
      priority: 'Medium',
      status: 'Pending',
    },
  ]);
  mockTasks([
    {
      id: '1',
      title: 'Due today',
      due_date: '2027-01-01',
      priority: 'Medium',
      status: 'Pending',
    },
  ]);

  render(<Dashboard displayName="Task Owner" />);

  expect(await screen.findByRole('article', { name: 'Overdue: 0' }))
    .toBeInTheDocument();
  expect(screen.queryByText('Overdue', { selector: '.overdue-label' }))
    .not.toBeInTheDocument();

  jest.setSystemTime(new Date(2027, 0, 2, 0, 5, 0));
  fireEvent.focus(window);

  await waitFor(() => {
    expect(screen.getByRole('article', { name: 'Overdue: 1' }))
      .toBeInTheDocument();
  });

  const row = screen.getByRole('row', { name: /Due today/ });
  expect(within(row).getByText('Overdue')).toBeInTheDocument();
});

// feature_id=REQ-002 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-007 ac_id=AC-016 verifies validation, preserved fields and committed create.
test('validates create fields and renders only committed task data', async () => {
  mockTasks([]);

  render(<Dashboard displayName="Task Owner" />);

  await screen.findByRole('heading', { name: 'No tasks yet' });
  fireEvent.click(screen.getByRole('button', { name: 'Add task from dashboard' }));
  fireEvent.click(screen.getByRole('button', { name: 'Save task' }));

  expect(screen.getByText('Title is required.')).toBeInTheDocument();
  expect(screen.getByLabelText('Title')).toHaveFocus();
  expect(window.fetch).toHaveBeenCalledTimes(1);

  fireEvent.change(screen.getByLabelText('Title'), {
    target: { value: ' Draft plan ' },
  });
  fireEvent.change(screen.getByLabelText('Description'), {
    target: { value: 'Keep this text' },
  });
  fireEvent.change(screen.getByLabelText('Due date'), {
    target: { value: '2027-02-03' },
  });
  fireEvent.change(screen.getByLabelText('Priority'), {
    target: { value: 'High' },
  });
  window.fetch.mockResolvedValueOnce({
    ok: false,
    status: 422,
    json: async () => ({
      field_errors: {
        title: 'Use a clearer title.',
      },
    }),
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save task' }));

  expect(await screen.findByText('Use a clearer title.')).toBeInTheDocument();
  expect(screen.getByLabelText('Title')).toHaveValue(' Draft plan ');
  expect(screen.getByLabelText('Description')).toHaveValue('Keep this text');
  expect(screen.getByRole('article', { name: 'Total: 0' })).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText('Title'), {
    target: { value: 'Draft client plan' },
  });
  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({
      id: 'created-1',
      title: 'Draft client plan',
      description: 'Keep this text',
      due_date: '2027-02-03',
      priority: 'High',
      status: 'Pending',
    }),
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save task' }));

  expect(await screen.findByRole('button', { name: 'Draft client plan' }))
    .toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Total: 1' })).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Pending: 1' })).toBeInTheDocument();
  expect(window.fetch).toHaveBeenLastCalledWith('/api/v1/tasks', expect.objectContaining({
    method: 'POST',
  }));
});

// feature_id=REQ-004 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-007 ac_id=AC-017 verifies status and counts wait for committed PATCH.
test('updates status views and counts only after status save commits', async () => {
  let resolveStatusSave;
  mockTasks([
    {
      id: '1',
      title: 'Send report',
      due_date: null,
      priority: 'Medium',
      status: 'Pending',
    },
  ]);
  window.fetch.mockImplementationOnce(() => new Promise((resolve) => {
    resolveStatusSave = resolve;
  }));

  render(<Dashboard displayName="Task Owner" />);

  await screen.findByRole('button', { name: 'Send report' });
  fireEvent.click(screen.getByRole('button', {
    name: 'Mark Send report as Completed',
  }));

  expect(screen.getByRole('article', { name: 'Pending: 1' })).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Completed: 0' })).toBeInTheDocument();

  resolveStatusSave({
    ok: true,
    json: async () => ({
      id: '1',
      title: 'Send report',
      due_date: null,
      priority: 'Medium',
      status: 'Completed',
    }),
  });

  await waitFor(() => {
    expect(screen.getByRole('article', { name: 'Pending: 0' }))
      .toBeInTheDocument();
  });
  expect(screen.getByRole('article', { name: 'Completed: 1' }))
    .toBeInTheDocument();
  expect(window.fetch).toHaveBeenLastCalledWith('/api/v1/tasks/1', expect.objectContaining({
    body: JSON.stringify({ status: 'Completed' }),
    method: 'PATCH',
  }));
});

// feature_id=REQ-005 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-007 ac_id=AC-018 verifies cancel avoids DELETE and confirm updates list.
test('cancels delete without request and confirms relative delete with count update', async () => {
  mockTasks([
    {
      id: '1',
      title: 'Keep task',
      due_date: null,
      priority: 'Low',
      status: 'Pending',
    },
    {
      id: '2',
      title: 'Remove task',
      due_date: null,
      priority: 'Medium',
      status: 'Completed',
    },
  ]);

  render(<Dashboard displayName="Task Owner" />);

  await screen.findByRole('button', { name: 'Remove task' });
  fireEvent.click(screen.getByRole('button', { name: 'Delete Remove task' }));
  expect(screen.getByRole('dialog', { name: 'Delete task?' }))
    .toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
  expect(window.fetch).toHaveBeenCalledTimes(1);
  expect(screen.getByRole('button', { name: 'Remove task' })).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Delete Remove task' }));
  window.fetch.mockResolvedValueOnce({
    ok: true,
    status: 204,
    json: async () => ({}),
  });
  fireEvent.click(screen.getByRole('button', { name: 'Delete task' }));

  await waitFor(() => {
    expect(screen.queryByRole('button', { name: 'Remove task' }))
      .not.toBeInTheDocument();
  });
  expect(screen.getByRole('article', { name: 'Total: 1' })).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Completed: 0' }))
    .toBeInTheDocument();
  expect(window.fetch).toHaveBeenLastCalledWith('/api/v1/tasks/2', expect.objectContaining({
    method: 'DELETE',
  }));
});
