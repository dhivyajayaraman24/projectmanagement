import { useEffect, useState } from 'react';

const CREDENTIALS_ENDPOINT = '/api/preview/login-credentials';
const LOGIN_ENDPOINT = '/api/preview/login';

export default function App() {
  const [credentials, setCredentials] = useState(null);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    let isCurrent = true;

    async function loadPreviewCredentials() {
      try {
        const response = await fetch(CREDENTIALS_ENDPOINT, {
          cache: 'no-store',
          credentials: 'same-origin',
        });
        if (!response.ok) {
          return;
        }
        const body = await response.json();
        if (!isCurrent) {
          return;
        }
        setCredentials(body);
        setEmail(body.email ?? '');
        setPassword(body.password ?? '');
      } catch {
        if (isCurrent) {
          setCredentials(null);
        }
      }
    }

    loadPreviewCredentials();

    return () => {
      isCurrent = false;
    };
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setIsSubmitting(true);

    try {
      const response = await fetch(LOGIN_ENDPOINT, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        credentials: 'same-origin',
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        setError('Invalid email or password.');
        return;
      }
      const body = await response.json();
      window.location.assign(body.redirectTo ?? '/dashboard');
    } catch {
      setError('Preview login is unavailable.');
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="app-shell">
      <section className="workspace" aria-labelledby="app-title">
        <div className="workspace-header">
          <p className="eyebrow">BuildIQ Preview</p>
          <h1 id="app-title">To-Do List Tracker</h1>
          <p className="summary">
            A focused launch shell for tracking tasks as the preview grows.
          </p>
        </div>

        <div className="preview-layout">
          <form className="login-panel" onSubmit={handleSubmit}>
            <h2>Preview sign in</h2>
            <label htmlFor="email">Email</label>
            <input
              id="email"
              name="email"
              autoComplete="username"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />

            <label htmlFor="password">Password</label>
            <input
              id="password"
              name="password"
              autoComplete="current-password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />

            {error ? (
              <p className="form-error" role="alert">
                {error}
              </p>
            ) : null}

            <button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Signing in' : 'Sign in'}
            </button>
          </form>

          <div className="empty-state" aria-label="Task list placeholder">
            <div className="empty-state-icon" aria-hidden="true">
              ✓
            </div>
            <div>
              <h2>Ready for your first task flow</h2>
              <p>
                The application shell is online and waiting for the task model.
              </p>
            </div>
          </div>

          {credentials ? (
            <div
              className="credentials-panel"
              aria-label="Preview login credentials"
            >
              <h2>Local preview account</h2>
              <dl>
                <div>
                  <dt>Email</dt>
                  <dd>{credentials.email}</dd>
                </div>
                <div>
                  <dt>Role</dt>
                  <dd>{credentials.role}</dd>
                </div>
                <div>
                  <dt>Password</dt>
                  <dd>{credentials.password}</dd>
                </div>
              </dl>
            </div>
          ) : null}
        </div>
      </section>
    </main>
  );
}
