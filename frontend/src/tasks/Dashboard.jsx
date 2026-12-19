import { useEffect, useRef, useState } from 'react';

import { fetchTasks } from './taskApi.js';
import TaskRows from './TaskRows.jsx';
import {
  STATUS_FILTERS,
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
  const requestIdRef = useRef(0);
  const searchRef = useRef(null);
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

  useEffect(() => {
    const controller = loadTasks();
    return () => {
      controller.abort();
      requestIdRef.current += 1;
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

  return (
    <section className="dashboard-shell" aria-labelledby="dashboard-title">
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
          onClick={onAddTask}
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
                      onDeleteTask={onDeleteTask}
                      onEditTask={onEditTask}
                      onSelectTask={onSelectTask}
                      onToggleTask={onToggleTask}
                      tasks={projectedTasks.filteredTasks}
                      todayKey={todayKey}
                    />
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState
                isDefaultView={isDefaultView}
                onAddTask={onAddTask}
                onClearSearch={handleClearSearch}
              />
            )}
          </>
        ) : null}
      </section>

      <footer className="private-footer">
        Private list for the signed-in owner.
      </footer>
    </section>
  );
}
