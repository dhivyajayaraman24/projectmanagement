import {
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
