import {
  formatDueDate,
  isTaskOverdue,
} from './taskProjection.js';

function toneClass(value) {
  return value.toLowerCase();
}

function TaskRow({
  onDeleteTask,
  onEditTask,
  onSelectTask,
  onToggleTask,
  statusPendingTaskId,
  task,
  todayKey,
}) {
  const overdue = isTaskOverdue(task, todayKey);
  const dueDateText = formatDueDate(task.dueDate);
  const statusPending = statusPendingTaskId === task.id;
  const completionLabel = task.status === 'Completed'
    ? `Move ${task.title} to Pending`
    : `Mark ${task.title} as Completed`;
  const completionText = task.status === 'Completed'
    ? 'Move to Pending'
    : 'Mark as Completed';

  return (
    <tr>
      <td data-label="Task">
        <div className="task-title-cell">
          <button
            type="button"
            className="completion-toggle"
            aria-label={completionLabel}
            aria-pressed={task.status === 'Completed'}
            disabled={statusPending}
            onClick={() => onToggleTask(task)}
          >
            {statusPending ? 'Saving' : completionText}
          </button>
          <button
            type="button"
            className="task-title-button"
            data-task-id={task.id}
            onClick={() => onSelectTask(task)}
          >
            {task.title}
          </button>
        </div>
      </td>
      <td data-label="Status">
        <span className={`tone-pill status-${toneClass(task.status)}`}>
          {task.status}
        </span>
        {overdue ? <span className="overdue-label">Overdue</span> : null}
      </td>
      <td data-label="Priority">
        <span className={`tone-pill priority-${toneClass(task.priority)}`}>
          {task.priority}
        </span>
      </td>
      <td data-label="Due date">
        {task.dueDate === null ? (
          <span aria-label="No due date">{dueDateText}</span>
        ) : (
          <time dateTime={task.dueDate}>{dueDateText}</time>
        )}
      </td>
      <td data-label="Actions">
        <div className="row-actions">
          <button
            type="button"
            className="icon-action"
            aria-label={`Edit ${task.title}`}
            title={`Edit ${task.title}`}
            data-edit-task-id={task.id}
            onClick={() => onEditTask(task)}
          >
            ✎
          </button>
          <button
            type="button"
            className="icon-action danger-action"
            aria-label={`Delete ${task.title}`}
            title={`Delete ${task.title}`}
            onClick={() => onDeleteTask(task)}
          >
            ×
          </button>
        </div>
      </td>
    </tr>
  );
}

export default function TaskRows({
  onDeleteTask,
  onEditTask,
  onSelectTask,
  onToggleTask,
  statusPendingTaskId = null,
  tasks,
  todayKey,
}) {
  return tasks.map((task) => (
    <TaskRow
      key={task.id}
      onDeleteTask={onDeleteTask}
      onEditTask={onEditTask}
      onSelectTask={onSelectTask}
      onToggleTask={onToggleTask}
      statusPendingTaskId={statusPendingTaskId}
      task={task}
      todayKey={todayKey}
    />
  ));
}
