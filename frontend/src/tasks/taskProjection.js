const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

export const STATUS_FILTERS = ['All', 'Pending', 'Completed'];

export function toLocalDateKey(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function normalizeTask(task) {
  return {
    id: String(task.id),
    title: String(task.title ?? ''),
    description: task.description ?? null,
    dueDate: normalizeDate(task.due_date),
    priority: normalizePriority(task.priority),
    status: normalizeStatus(task.status),
  };
}

export function projectTasks(tasks, { statusFilter, query, todayKey }) {
  const normalizedTasks = tasks.map((task) => normalizeTask(task));
  const counts = summarizeTasks(normalizedTasks, todayKey);
  const trimmedQuery = query.trim().toLowerCase();

  const filteredTasks = normalizedTasks.filter((task) => {
    const matchesStatus = statusFilter === 'All' || task.status === statusFilter;
    const matchesQuery = (
      trimmedQuery === ''
      || task.title.toLowerCase().includes(trimmedQuery)
    );
    return matchesStatus && matchesQuery;
  });

  return {
    counts,
    filteredTasks,
    totalTasks: normalizedTasks.length,
    visibleTasks: filteredTasks.length,
  };
}

export function summarizeTasks(tasks, todayKey = toLocalDateKey()) {
  return tasks.reduce(
    (summary, task) => {
      const isCompleted = task.status === 'Completed';
      const isPending = task.status === 'Pending';
      const isOverdue = isPending
        && task.dueDate !== null
        && task.dueDate < todayKey;

      return {
        total: summary.total + 1,
        pending: summary.pending + (isPending ? 1 : 0),
        completed: summary.completed + (isCompleted ? 1 : 0),
        overdue: summary.overdue + (isOverdue ? 1 : 0),
      };
    },
    {
      total: 0,
      pending: 0,
      completed: 0,
      overdue: 0,
    },
  );
}

export function isTaskOverdue(task, todayKey = toLocalDateKey()) {
  return (
    task.status === 'Pending'
    && task.dueDate !== null
    && task.dueDate < todayKey
  );
}

export function formatDueDate(dueDate) {
  if (dueDate === null) {
    return '-';
  }

  const [year, month, day] = dueDate.split('-').map((part) => Number(part));
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  }).format(new Date(year, month - 1, day));
}

function normalizeDate(value) {
  if (typeof value !== 'string' || !DATE_PATTERN.test(value)) {
    return null;
  }
  return value;
}

function normalizePriority(value) {
  return ['Low', 'Medium', 'High'].includes(value) ? value : 'Medium';
}

function normalizeStatus(value) {
  return value === 'Completed' ? 'Completed' : 'Pending';
}
