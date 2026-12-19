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
  task,
  todayKey,
}) {
  const overdue = isTaskOverdue(task, todayKey);
  const dueDateText = formatDueDate(task.dueDate);
  const completionLabel = task.status === 'Completed'
    ? `Mark ${task.title} pending`
    : `Mark ${task.title} complete`;

  return (
    <tr>
      <td data-label="Task">
        <div className="task-title-cell">
          <button
            type="button"
            className="completion-toggle"
            aria-label={completionLabel}
            aria-pressed={task.status === 'Completed'}
            onClick={() => onToggleTask(task)}
          >
            {task.status === 'Completed' ? '✓' : ''}
          </button>
          <button
            type="button"
            className="task-title-button"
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
      task={task}
      todayKey={todayKey}
    />
  ));
}
