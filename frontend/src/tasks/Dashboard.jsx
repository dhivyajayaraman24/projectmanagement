import { useEffect, useRef, useState } from 'react';

import DeleteDialog from './DeleteDialog.jsx';
import TaskDialog from './TaskDialog.jsx';
import {
  createTask,
  deleteTask,
  fetchTasks,
  updateTask,
} from './taskApi.js';
import TaskRows from './TaskRows.jsx';
import {
  STATUS_FILTERS,
  normalizeTask,
  projectTasks,
  toLocalDateKey,
} from './taskProjection.js';

function DashboardArt() {
  return (
    <div className="dashboard-art" aria-hidden="true">
      <span />
      <span />
      <span />
    </div>
  );
}

function CountCard({ label, value }) {
  return (
    <article className="count-card" aria-label={`${label}: ${value}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </article>
  );
}

function EmptyState({ isDefaultView, onAddTask, onClearSearch }) {
  if (isDefaultView) {
    return (
      <div className="empty-state">
        <h2>No tasks yet</h2>
        <p>Your private list is ready when the first task arrives.</p>
        <button type="button" className="primary-action" onClick={onAddTask}>
          Add task
        </button>
      </div>
    );
  }

  return (
    <div className="empty-state">
      <h2>No matching tasks</h2>
      <p>Clear or change the search or status filter to widen the list.</p>
      <button type="button" className="secondary-button" onClick={onClearSearch}>
        Clear search
      </button>
    </div>
  );
}

export default function Dashboard({
  displayName,
  headingRef,
  onAddTask = () => {},
  onDeleteTask = () => {},
  onEditTask = () => {},
  onSelectTask = () => {},
  onToggleTask = () => {},
}) {
  const [tasks, setTasks] = useState([]);
  const [statusFilter, setStatusFilter] = useState('All');
  const [query, setQuery] = useState('');
  const [todayKey, setTodayKey] = useState(() => toLocalDateKey());
  const [snapshotState, setSnapshotState] = useState({
    status: 'loading',
    error: '',
  });
  const [taskDialog, setTaskDialog] = useState({
    open: false,
    mode: 'create',
    task: null,
    error: '',
    fieldErrors: {},
  });
  const [deleteDialog, setDeleteDialog] = useState({
    open: false,
    task: null,
    error: '',
  });
  const [mutationState, setMutationState] = useState({
    type: null,
    taskId: null,
  });
  const [liveMessage, setLiveMessage] = useState('');
  const requestIdRef = useRef(0);
  const mutationIdRef = useRef(0);
  const searchRef = useRef(null);
  const addButtonRef = useRef(null);
  const restoreFocusRef = useRef(null);
  const projectedTasks = projectTasks(tasks, {
    statusFilter,
    query,
    todayKey,
  });
  const isDefaultView = statusFilter === 'All' && query.trim() === '';

  function loadTasks({ showLoading = true } = {}) {
    const controller = new AbortController();
    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    if (showLoading) {
      setSnapshotState({ status: 'loading', error: '' });
    }

    fetchTasks({ signal: controller.signal })
      .then((loadedTasks) => {
        if (requestIdRef.current !== requestId) {
          return;
        }
        setTodayKey(toLocalDateKey());
        setTasks(loadedTasks);
        setSnapshotState({ status: 'ready', error: '' });
      })
      .catch((error) => {
        if (controller.signal.aborted) {
          return;
        }
        setSnapshotState({
          status: 'error',
          error: error.message || 'Unable to load tasks.',
        });
      });

    return controller;
  }

  function refreshTasks({ showLoading = false } = {}) {
    const controller = loadTasks({ showLoading });
    return controller;
  }

  useEffect(() => {
    const controller = loadTasks();
    return () => {
      controller.abort();
      requestIdRef.current += 1;
      mutationIdRef.current += 1;
    };
  }, []);

  useEffect(() => {
    function refreshOnRevisit() {
      setTodayKey(toLocalDateKey());
      loadTasks({ showLoading: false });
    }

    function handleVisibilityChange() {
      if (document.visibilityState === 'visible') {
        refreshOnRevisit();
      }
    }

    window.addEventListener('focus', refreshOnRevisit);
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      window.removeEventListener('focus', refreshOnRevisit);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, []);

  function handleClearSearch() {
    setQuery('');
    searchRef.current?.focus();
  }

  function rememberFocus(fallback) {
    restoreFocusRef.current = document.activeElement || fallback || null;
  }

  function restoreFocus(preferredTaskId = null) {
    window.setTimeout(() => {
      if (preferredTaskId) {
        const taskButton = Array.from(
          document.querySelectorAll('[data-task-id]'),
        ).find((button) => button.dataset.taskId === preferredTaskId);
        if (taskButton) {
          taskButton.focus();
          return;
        }
      }

      if (restoreFocusRef.current?.isConnected) {
        restoreFocusRef.current.focus();
        return;
      }

      searchRef.current?.focus();
    }, 0);
  }

  function mergeCommittedTask(committedTask) {
    const normalizedCommitted = normalizeTask(committedTask);
    setTasks((currentTasks) => {
      const taskExists = currentTasks.some(
        (task) => String(task.id) === normalizedCommitted.id,
      );
      if (!taskExists) {
        return [...currentTasks, committedTask];
      }
      return currentTasks.map((task) => (
        String(task.id) === normalizedCommitted.id ? committedTask : task
      ));
    });
    return normalizedCommitted;
  }

  function removeCommittedTask(taskId) {
    setTasks((currentTasks) => currentTasks.filter(
      (task) => String(task.id) !== String(taskId),
    ));
  }

  function openCreateDialog() {
    rememberFocus(addButtonRef.current);
    onAddTask();
    setTaskDialog({
      open: true,
      mode: 'create',
      task: null,
      error: '',
      fieldErrors: {},
    });
  }

  function openEditDialog(task) {
    rememberFocus(null);
    onEditTask(task);
    setTaskDialog({
      open: true,
      mode: 'edit',
      task: normalizeTask(task),
      error: '',
      fieldErrors: {},
    });
  }

  function openSelectedTaskDialog(task) {
    rememberFocus(null);
    onSelectTask(task);
    setTaskDialog({
      open: true,
      mode: 'edit',
      task: normalizeTask(task),
      error: '',
      fieldErrors: {},
    });
  }

  function closeTaskDialog() {
    setTaskDialog((currentDialog) => ({
      ...currentDialog,
      open: false,
      error: '',
      fieldErrors: {},
    }));
    restoreFocus(taskDialog.task?.id ?? null);
  }

  function openDeleteDialog(task) {
    rememberFocus(null);
    onDeleteTask(task);
    setDeleteDialog({
      open: true,
      task: normalizeTask(task),
      error: '',
    });
  }

  function closeDeleteDialog() {
    setDeleteDialog((currentDialog) => ({
      ...currentDialog,
      open: false,
      error: '',
    }));
    restoreFocus(deleteDialog.task?.id ?? null);
  }

  async function handleSaveTask(payload) {
    const mutationId = mutationIdRef.current + 1;
    mutationIdRef.current = mutationId;
    const isEdit = taskDialog.mode === 'edit';
    const taskId = taskDialog.task?.id;
    setMutationState({ type: 'save', taskId: taskId ?? null });
    setTaskDialog((currentDialog) => ({
      ...currentDialog,
      error: '',
      fieldErrors: {},
    }));

    try {
      const committedTask = isEdit
        ? await updateTask(taskId, payload)
        : await createTask(payload);
      if (mutationIdRef.current !== mutationId) {
        return;
      }
      const normalizedCommitted = mergeCommittedTask(committedTask);
      setTaskDialog({
        open: false,
        mode: 'create',
        task: null,
        error: '',
        fieldErrors: {},
      });
      setLiveMessage(isEdit ? 'Task changes saved.' : 'Task saved.');
      restoreFocus(normalizedCommitted.id);
    } catch (error) {
      if (mutationIdRef.current !== mutationId) {
        return;
      }
      setTaskDialog((currentDialog) => ({
        ...currentDialog,
        error: error.status === undefined && !isEdit
          ? 'The save result is unclear. Tasks were refreshed before retry.'
          : error.message,
        fieldErrors: error.fieldErrors ?? {},
      }));
      setLiveMessage('Task was not saved.');
      if (error.status === undefined && !isEdit) {
        refreshTasks({ showLoading: false });
      }
    } finally {
      if (mutationIdRef.current === mutationId) {
        setMutationState({ type: null, taskId: null });
      }
    }
  }

  async function handleToggleTask(task) {
    const normalizedTask = normalizeTask(task);
    const nextStatus = normalizedTask.status === 'Completed'
      ? 'Pending'
      : 'Completed';
    const mutationId = mutationIdRef.current + 1;
    mutationIdRef.current = mutationId;
    onToggleTask(task);
    setMutationState({ type: 'status', taskId: normalizedTask.id });

    try {
      const committedTask = await updateTask(normalizedTask.id, {
        status: nextStatus,
      });
      if (mutationIdRef.current !== mutationId) {
        return;
      }
      mergeCommittedTask(committedTask);
      setLiveMessage(
        nextStatus === 'Completed'
          ? 'Task marked completed.'
          : 'Task moved to pending.',
      );
      restoreFocus(normalizedTask.id);
    } catch {
      if (mutationIdRef.current !== mutationId) {
        return;
      }
      setLiveMessage('Status was not changed. Saved state is still shown.');
      refreshTasks({ showLoading: false });
    } finally {
      if (mutationIdRef.current === mutationId) {
        setMutationState({ type: null, taskId: null });
      }
    }
  }

  async function handleConfirmDelete() {
    const task = deleteDialog.task;
    if (!task) {
      return;
    }

    const mutationId = mutationIdRef.current + 1;
    mutationIdRef.current = mutationId;
    setMutationState({ type: 'delete', taskId: task.id });
    setDeleteDialog((currentDialog) => ({
      ...currentDialog,
      error: '',
    }));

    try {
      await deleteTask(task.id);
      if (mutationIdRef.current !== mutationId) {
        return;
      }
      removeCommittedTask(task.id);
      setDeleteDialog({
        open: false,
        task: null,
        error: '',
      });
      setTaskDialog({
        open: false,
        mode: 'create',
        task: null,
        error: '',
        fieldErrors: {},
      });
      setLiveMessage('Task deleted.');
      restoreFocus(null);
    } catch (error) {
      if (mutationIdRef.current !== mutationId) {
        return;
      }
      const message = error.status === 404
        ? 'The task was not found. The list was refreshed.'
        : 'Deletion result is unclear. Refresh before retrying.';
      setDeleteDialog((currentDialog) => ({
        ...currentDialog,
        error: message,
      }));
      setLiveMessage('Task deletion was not confirmed.');
      refreshTasks({ showLoading: false });
    } finally {
      if (mutationIdRef.current === mutationId) {
        setMutationState({ type: null, taskId: null });
      }
    }
  }

  function openDeleteFromTaskDialog() {
    if (taskDialog.task) {
      openDeleteDialog(taskDialog.task);
    }
  }

  return (
    <section className="dashboard-shell" aria-labelledby="dashboard-title">
      <div className="sr-only" role="status" aria-live="polite">
        {liveMessage}
      </div>
      <div className="dashboard-hero">
        <div>
          <p className="eyebrow">Private workspace</p>
          <h1 id="dashboard-title" ref={headingRef} tabIndex="-1">
            Task dashboard
          </h1>
          <p>
            Welcome back{displayName ? `, ${displayName}` : ''}. This is the
            full private owner snapshot for the active session.
          </p>
        </div>
        <button
          type="button"
          className="primary-action add-task"
          aria-label="Add task from dashboard"
          ref={addButtonRef}
          onClick={openCreateDialog}
        >
          Add task
        </button>
        <DashboardArt />
      </div>

      <div className="count-grid" aria-label="Task summary">
        <CountCard label="Total" value={projectedTasks.counts.total} />
        <CountCard label="Pending" value={projectedTasks.counts.pending} />
        <CountCard label="Completed" value={projectedTasks.counts.completed} />
        <CountCard label="Overdue" value={projectedTasks.counts.overdue} />
      </div>

      <section className="tasks-panel" aria-labelledby="tasks-panel-title">
        <div className="panel-heading">
          <h2 id="tasks-panel-title">My tasks</h2>
          <div className="search-wrap">
            <label htmlFor="task-search">Search tasks</label>
            <div className="search-control">
              <input
                id="task-search"
                ref={searchRef}
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search by title"
              />
              <button
                type="button"
                className="clear-button"
                onClick={handleClearSearch}
                disabled={query === ''}
              >
                Clear
              </button>
            </div>
          </div>
        </div>

        <div className="filter-tabs" aria-label="Task status filter">
          {STATUS_FILTERS.map((filter) => (
            <button
              key={filter}
              type="button"
              className={statusFilter === filter ? 'active-filter' : ''}
              aria-pressed={statusFilter === filter}
              onClick={() => setStatusFilter(filter)}
            >
              {filter}
            </button>
          ))}
        </div>

        {snapshotState.status === 'loading' ? (
          <div className="state-message" role="status">
            Loading tasks
          </div>
        ) : null}

        {snapshotState.status === 'error' ? (
          <div className="state-message error-message" role="alert">
            <p>{snapshotState.error}</p>
            <button type="button" className="secondary-button" onClick={loadTasks}>
              Retry
            </button>
          </div>
        ) : null}

        {snapshotState.status === 'ready' ? (
          <>
            <p className="result-count" aria-live="polite">
              Showing {projectedTasks.visibleTasks} of {projectedTasks.totalTasks} tasks
            </p>
            {projectedTasks.visibleTasks > 0 ? (
              <div className="task-table-wrap">
                <table className="task-table">
                  <thead>
                    <tr>
                      <th scope="col">Task</th>
                      <th scope="col">Status</th>
                      <th scope="col">Priority</th>
                      <th scope="col">Due date</th>
                      <th scope="col">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    <TaskRows
                      onDeleteTask={openDeleteDialog}
                      onEditTask={openEditDialog}
                      onSelectTask={openSelectedTaskDialog}
                      onToggleTask={handleToggleTask}
                      statusPendingTaskId={
                        mutationState.type === 'status'
                          ? mutationState.taskId
                          : null
                      }
                      tasks={projectedTasks.filteredTasks}
                      todayKey={todayKey}
                    />
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState
                isDefaultView={isDefaultView}
                onAddTask={openCreateDialog}
                onClearSearch={handleClearSearch}
              />
            )}
          </>
        ) : null}
      </section>

      <footer className="private-footer">
        Private list for the signed-in owner.
      </footer>

      <TaskDialog
        errorMessage={taskDialog.error}
        fieldErrors={taskDialog.fieldErrors}
        mode={taskDialog.mode}
        onCancel={closeTaskDialog}
        onDelete={openDeleteFromTaskDialog}
        onSave={handleSaveTask}
        open={taskDialog.open}
        pending={mutationState.type === 'save'}
        task={taskDialog.task}
      />
      <DeleteDialog
        errorMessage={deleteDialog.error}
        onCancel={closeDeleteDialog}
        onConfirm={handleConfirmDelete}
        open={deleteDialog.open}
        pending={mutationState.type === 'delete'}
        task={deleteDialog.task}
      />
    </section>
  );
}
