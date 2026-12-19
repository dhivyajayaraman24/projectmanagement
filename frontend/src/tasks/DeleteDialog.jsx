import { useEffect, useId, useRef } from 'react';

export default function DeleteDialog({
  errorMessage,
  onCancel,
  onConfirm,
  open,
  pending,
  task,
}) {
  const titleId = useId();
  const descriptionId = useId();
  const cancelRef = useRef(null);

  useEffect(() => {
    if (open) {
      window.setTimeout(() => cancelRef.current?.focus(), 0);
    }
  }, [open]);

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

  if (!open || !task) {
    return null;
  }

  return (
    <div className="dialog-backdrop" role="presentation">
      <section
        aria-describedby={descriptionId}
        aria-labelledby={titleId}
        aria-modal="true"
        className="task-dialog delete-dialog"
        role="dialog"
      >
        <div className="dialog-heading">
          <div>
            <p className="eyebrow">Permanent deletion</p>
            <h2 id={titleId}>Delete task?</h2>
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

        <p id={descriptionId} className="dialog-status-text">
          Delete "{task.title}"? This action is permanent.
        </p>

        {errorMessage ? (
          <div className="form-error" role="alert">
            {errorMessage}
          </div>
        ) : null}

        <div className="dialog-actions">
          <span className="dialog-action-spacer" />
          <button
            type="button"
            className="secondary-button"
            ref={cancelRef}
            onClick={onCancel}
            disabled={pending}
          >
            Cancel
          </button>
          <button
            type="button"
            className="danger-button"
            onClick={onConfirm}
            disabled={pending}
          >
            {pending ? 'Deleting' : 'Delete task'}
          </button>
        </div>
      </section>
    </div>
  );
}
