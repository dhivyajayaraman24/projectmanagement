export async function fetchTasks({ signal } = {}) {
  const response = await fetch('/api/v1/tasks', {
    cache: 'no-store',
    credentials: 'same-origin',
    signal,
  });

  if (!response.ok) {
    throw new Error('Unable to load tasks.');
  }

  const tasks = await response.json();
  return Array.isArray(tasks) ? tasks : [];
}
