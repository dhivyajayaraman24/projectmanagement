import { useEffect, useId, useState } from 'react';

import {
  getPreviewCredentials,
  submitPreviewLogin,
} from './sessionApi.js';

const EMPTY_VALUES = {
  email: '',
  password: '',
};

export default function PreviewLogin({ headingRef, onCancel, onComplete }) {
  const emailId = useId();
  const passwordId = useId();
  const [credentials, setCredentials] = useState(null);
  const [values, setValues] = useState(EMPTY_VALUES);
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    async function loadCredentials() {
      try {
        const hint = await getPreviewCredentials({
          signal: controller.signal,
        });
        if (!controller.signal.aborted) {
          setCredentials(hint ?? null);
        }
      } catch {
        if (!controller.signal.aborted) {
          setCredentials(null);
        }
      }
    }

    loadCredentials();

    return () => {
      controller.abort();
    };
  }, []);

  function clearForm() {
    setValues(EMPTY_VALUES);
    setError('');
  }

  function handleCancel() {
    clearForm();
    onCancel();
  }

  function updateValue(event) {
    const { name, value } = event.target;
    setValues((currentValues) => ({
      ...currentValues,
      [name]: value,
    }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setIsSubmitting(true);

    try {
      const result = await submitPreviewLogin(values);
      clearForm();
      onComplete(result.redirectTo ?? '/dashboard');
    } catch (submissionError) {
      setError(submissionError.message);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form className="preview-login" onSubmit={handleSubmit}>
      <div>
        <h2 ref={headingRef} tabIndex="-1">
          Preview sign in
        </h2>
        <p>
          Local preview mode uses a backend-owned test account for this
          machine only.
        </p>
      </div>

      {credentials ? (
        <div className="credential-hint" aria-label="Preview login credentials">
          <span>Preview account</span>
          <dl>
            <div>
              <dt>Email</dt>
              <dd>{credentials.email}</dd>
            </div>
            <div>
              <dt>Password</dt>
              <dd>{credentials.password}</dd>
            </div>
          </dl>
        </div>
      ) : null}

      <label htmlFor={emailId}>Email</label>
      <input
        id={emailId}
        name="email"
        autoComplete="username"
        type="email"
        value={values.email}
        onChange={updateValue}
        required
      />

      <label htmlFor={passwordId}>Password</label>
      <input
        id={passwordId}
        name="password"
        autoComplete="current-password"
        type="password"
        value={values.password}
        onChange={updateValue}
        required
      />

      {error ? (
        <p className="form-error" role="alert">
          {error}
        </p>
      ) : null}

      <div className="form-actions">
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'Signing in' : 'Sign in'}
        </button>
        <button type="button" className="secondary-button" onClick={handleCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
