import {
  formatDueDate,
  isTaskOverdue,
  normalizeTask,
  projectTasks,
  summarizeTasks,
  toLocalDateKey,
} from './taskProjection.js';

const sampleTasks = [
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
  {
    id: '3',
    title: 'Call client',
    due_date: null,
    priority: 'Medium',
    status: 'Pending',
  },
];

// feature_id=REQ-007 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-006 ac_id=AC-014 verifies search and status intersect after counts.
test('filters title search and status without changing summary counts', () => {
  const projection = projectTasks(sampleTasks, {
    statusFilter: 'Pending',
    query: ' report ',
    todayKey: '2027-01-02',
  });

  expect(projection.counts).toEqual({
    total: 3,
    pending: 2,
    completed: 1,
    overdue: 1,
  });
  expect(projection.filteredTasks).toHaveLength(1);
  expect(projection.filteredTasks[0].title).toBe('Send report');
});

// feature_id=REQ-006 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-006 ac_id=AC-015 verifies overdue uses local calendar date strings.
test('counts only pending tasks before the local date as overdue', () => {
  expect(toLocalDateKey(new Date(2027, 0, 2, 3, 4, 5))).toBe('2027-01-02');
  expect(summarizeTasks(projectTasks(sampleTasks, {
    statusFilter: 'All',
    query: '',
    todayKey: '2027-01-02',
  }).filteredTasks, '2027-01-02')).toEqual({
    total: 3,
    pending: 2,
    completed: 1,
    overdue: 1,
  });
});

// feature_id=REQ-006 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-008 ac_id=AC-019 verifies explicit status and default mapping.
test('normalizes explicit completed status and safe defaults', () => {
  expect(normalizeTask({
    id: 7,
    title: null,
    due_date: 'invalid',
    priority: 'Urgent',
    status: 'Completed',
  })).toEqual({
    id: '7',
    title: '',
    description: null,
    dueDate: null,
    priority: 'Medium',
    status: 'Completed',
  });
  expect(normalizeTask({
    id: 8,
    title: 'Draft',
    due_date: '2027-02-03',
    priority: 'High',
    status: 'Archived',
  }).status).toBe('Pending');
});

// feature_id=REQ-007 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-008 ac_id=AC-019 verifies title matching and full snapshot counts.
test('search matches titles only while counts use full task snapshot', () => {
  const projection = projectTasks([
    {
      id: '1',
      title: 'Quarterly report',
      description: 'contains needle',
      due_date: '2027-01-01',
      priority: 'High',
      status: 'Pending',
    },
    {
      id: '2',
      title: 'Needle follow up',
      description: 'not relevant',
      due_date: '2027-01-03',
      priority: 'Medium',
      status: 'Completed',
    },
  ], {
    statusFilter: 'All',
    query: 'needle',
    todayKey: '2027-01-02',
  });

  expect(projection.filteredTasks).toHaveLength(1);
  expect(projection.filteredTasks[0].title).toBe('Needle follow up');
  expect(projection.counts).toEqual({
    total: 2,
    pending: 1,
    completed: 1,
    overdue: 1,
  });
});

// feature_id=REQ-006 run_id=781dcfb139e6420abb9b0587b7b122b0
// task_id=TASK-008 ac_id=AC-019 verifies local-midnight date formatting.
test('formats due dates at local midnight without UTC date drift', () => {
  const task = normalizeTask({
    id: '1',
    title: 'Local date',
    due_date: '2027-01-02',
    priority: 'Low',
    status: 'Pending',
  });

  expect(isTaskOverdue(task, '2027-01-02')).toBe(false);
  expect(isTaskOverdue(task, '2027-01-03')).toBe(true);
  expect(formatDueDate('2027-01-02')).toContain('2027');
});
