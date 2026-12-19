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

export async function createTask(task, { signal } = {}) {
  const response = await fetch('/api/v1/tasks', {
    method: 'POST',
    cache: 'no-store',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(task),
    signal,
  });

  if (!response.ok) {
    throw await taskRequestError(response, 'Unable to save task.');
  }

  return response.json();
}

export async function updateTask(taskId, patch, { signal } = {}) {
  const response = await fetch(`/api/v1/tasks/${encodeURIComponent(taskId)}`, {
    method: 'PATCH',
    cache: 'no-store',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(patch),
    signal,
  });

  if (!response.ok) {
    throw await taskRequestError(response, 'Unable to save task.');
  }

  return response.json();
}

export async function deleteTask(taskId, { signal } = {}) {
  const response = await fetch(`/api/v1/tasks/${encodeURIComponent(taskId)}`, {
    method: 'DELETE',
    cache: 'no-store',
    credentials: 'same-origin',
    signal,
  });

  if (response.status === 204) {
    return;
  }

  if (!response.ok) {
    throw await taskRequestError(response, 'Unable to delete task.');
  }

  throw new Error('Unable to confirm deletion.');
}

async function taskRequestError(response, fallbackMessage) {
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  const error = new Error(messageFromPayload(payload, fallbackMessage));
  error.status = response.status;
  error.fieldErrors = fieldErrorsFromPayload(payload);
  return error;
}

function messageFromPayload(payload, fallbackMessage) {
  if (typeof payload?.message === 'string' && payload.message.trim() !== '') {
    return payload.message;
  }
  if (typeof payload?.detail === 'string' && payload.detail.trim() !== '') {
    return payload.detail;
  }
  return fallbackMessage;
}

function fieldErrorsFromPayload(payload) {
  if (payload?.field_errors && typeof payload.field_errors === 'object') {
    return payload.field_errors;
  }

  if (!Array.isArray(payload?.detail)) {
    return {};
  }

  return payload.detail.reduce((errors, item) => {
    const field = Array.isArray(item.loc) ? item.loc.at(-1) : null;
    if (typeof field === 'string' && typeof item.msg === 'string') {
      return {
        ...errors,
        [field]: item.msg,
      };
    }
    return errors;
  }, {});
}
