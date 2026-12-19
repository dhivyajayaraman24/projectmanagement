import { useEffect, useId, useRef, useState } from 'react';

const PRIORITIES = ['Low', 'Medium', 'High'];

function initialValues(task) {
  return {
    title: task?.title ?? '',
    description: task?.description ?? '',
    dueDate: task?.dueDate ?? '',
    priority: task?.priority ?? 'Medium',
  };
}

function payloadFromValues(values, status) {
  return {
    title: values.title.trim(),
    description: values.description.trim() === ''
      ? null
      : values.description.trim(),
    due_date: values.dueDate === '' ? null : values.dueDate,
    priority: values.priority,
    status,
  };
}

export default function TaskDialog({
  errorMessage,
  fieldErrors,
  mode,
  onCancel,
  onDelete,
  onSave,
  open,
  pending,
  task,
}) {
  const titleId = useId();
  const messageId = useId();
  const titleInputRef = useRef(null);
  const descriptionRef = useRef(null);
  const dueDateRef = useRef(null);
  const priorityRef = useRef(null);
  const [values, setValues] = useState(() => initialValues(task));
  const [localErrors, setLocalErrors] = useState({});
  const isEdit = mode === 'edit';
  const status = task?.status ?? 'Pending';
  const visibleFieldErrors = {
    ...localErrors,
    ...fieldErrors,
  };

  useEffect(() => {
    if (open) {
      setValues(initialValues(task));
      setLocalErrors({});
      window.setTimeout(() => titleInputRef.current?.focus(), 0);
    }
  }, [open, task]);

  useEffect(() => {
    if (!open) {
      return undefined;
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape' && !pending) {
        event.preventDefault();
        onCancel();
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [onCancel, open, pending]);

  useEffect(() => {
    if (open && Object.keys(fieldErrors).length > 0) {
      focusFirstInvalid(fieldErrors);
    }
  }, [fieldErrors, open]);

  if (!open) {
    return null;
  }

  function updateField(field, value) {
    setValues((currentValues) => ({
      ...currentValues,
      [field]: value,
    }));
    setLocalErrors((currentErrors) => ({
      ...currentErrors,
      [field]: '',
    }));
  }

  function focusFirstInvalid(errors) {
    if (errors.title) {
      titleInputRef.current?.focus();
      return;
    }
    if (errors.description) {
      descriptionRef.current?.focus();
      return;
    }
    if (errors.due_date || errors.dueDate) {
      dueDateRef.current?.focus();
      return;
    }
    if (errors.priority) {
      priorityRef.current?.focus();
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    const nextErrors = {};
    if (values.title.trim() === '') {
      nextErrors.title = 'Title is required.';
    }

    setLocalErrors(nextErrors);
    if (Object.values(nextErrors).some((message) => message !== '')) {
      focusFirstInvalid(nextErrors);
      return;
    }

    onSave(payloadFromValues(values, status));
  }

  return (
    <div className="dialog-backdrop" role="presentation">
      <section
        aria-describedby={messageId}
        aria-labelledby={titleId}
        aria-modal="true"
        className="task-dialog"
        role="dialog"
      >
        <div className="dialog-heading">
          <div>
            <p className="eyebrow">{isEdit ? 'Saved task' : 'New task'}</p>
            <h2 id={titleId}>{isEdit ? 'Edit task' : 'Add task'}</h2>
          </div>
          <button
            type="button"
            className="icon-action"
            aria-label="Close"
            onClick={onCancel}
            disabled={pending}
          >
            &times;
          </button>
        </div>

        <p id={messageId} className="dialog-status-text">
          {isEdit ? `Status: ${status}` : 'Status: Pending until completed.'}
        </p>

        <form className="task-form" onSubmit={handleSubmit} noValidate>
          {errorMessage ? (
            <div className="form-error" role="alert">
              {errorMessage}
            </div>
          ) : null}

          <div className="field-group">
            <label htmlFor="task-title">Title</label>
            <input
              id="task-title"
              ref={titleInputRef}
              type="text"
              value={values.title}
              onChange={(event) => updateField('title', event.target.value)}
              aria-invalid={visibleFieldErrors.title ? 'true' : 'false'}
              aria-describedby={visibleFieldErrors.title ? 'task-title-error' : undefined}
              required
            />
            {visibleFieldErrors.title ? (
              <span id="task-title-error" className="field-error">
                {visibleFieldErrors.title}
              </span>
            ) : null}
          </div>

          <div className="field-group">
            <label htmlFor="task-description">Description</label>
            <textarea
              id="task-description"
              ref={descriptionRef}
              value={values.description}
              onChange={(event) => updateField('description', event.target.value)}
              rows="4"
            />
          </div>

          <div className="form-grid">
            <div className="field-group">
              <label htmlFor="task-due-date">Due date</label>
              <input
                id="task-due-date"
                ref={dueDateRef}
                type="date"
                value={values.dueDate}
                onChange={(event) => updateField('dueDate', event.target.value)}
                aria-invalid={
                  visibleFieldErrors.due_date || visibleFieldErrors.dueDate
                    ? 'true'
                    : 'false'
                }
              />
              {visibleFieldErrors.due_date || visibleFieldErrors.dueDate ? (
                <span className="field-error">
                  {visibleFieldErrors.due_date || visibleFieldErrors.dueDate}
                </span>
              ) : null}
            </div>

            <div className="field-group">
              <label htmlFor="task-priority">Priority</label>
              <select
                id="task-priority"
                ref={priorityRef}
                value={values.priority}
                onChange={(event) => updateField('priority', event.target.value)}
              >
                {PRIORITIES.map((priority) => (
                  <option key={priority} value={priority}>
                    {priority}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="dialog-actions">
            {isEdit ? (
              <button
                type="button"
                className="danger-button"
                onClick={onDelete}
                disabled={pending}
              >
                Delete task
              </button>
            ) : null}
            <span className="dialog-action-spacer" />
            <button
              type="button"
              className="secondary-button"
              onClick={onCancel}
              disabled={pending}
            >
              Cancel
            </button>
            <button type="submit" className="primary-action" disabled={pending}>
              {pending ? 'Saving' : isEdit ? 'Save changes' : 'Save task'}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
