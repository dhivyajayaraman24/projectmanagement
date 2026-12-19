import { useEffect, useRef, useState } from 'react';

import Welcome from './auth/Welcome.jsx';
import { getSession } from './auth/sessionApi.js';

const PREVIEW_VALUES = new Set(['1', 'true', 'yes', 'on', 'local', 'preview']);

function previewModeEnabled() {
  const value = String(globalThis.__BUILDIQ_PREVIEW_MODE__ ?? '');
  return PREVIEW_VALUES.has(value.trim().toLowerCase());
}

function signInOutcomeFromLocation() {
  const params = new URLSearchParams(window.location.search);
  const outcome = params.get('signin');
  return outcome === 'incomplete' ? outcome : null;
}

function BrandMark() {
  return (
    <span className="brand-mark" aria-hidden="true">
      <span className="brand-lock" />
      <span className="brand-list">
        <span />
        <span />
        <span />
      </span>
    </span>
  );
}

function Masthead({
  csrfProof,
  displayName,
  isDark,
  isSignedIn,
  onLogout,
  onToggleTheme,
}) {
  return (
    <header className="masthead">
      <a className="skip-link" href="#main-content">
        Skip to workspace
      </a>
      <div className="brand">
        <BrandMark />
        <span>To-Do List Tracker</span>
      </div>
      <div className="masthead-actions">
        <button
          type="button"
          className="icon-button"
          onClick={onToggleTheme}
          aria-label={isDark ? 'Use light theme' : 'Use dark theme'}
          title={isDark ? 'Use light theme' : 'Use dark theme'}
        >
          {isDark ? 'L' : 'D'}
        </button>
        {isSignedIn ? (
          <form
            className="logout-form"
            method="post"
            action="/auth/logout"
            onSubmit={onLogout}
          >
            <span className="display-name">{displayName}</span>
            <input type="hidden" name="csrf_proof" value={csrfProof ?? ''} />
            <button type="submit" className="text-button">
              Sign out
            </button>
          </form>
        ) : null}
      </div>
    </header>
  );
}

function Dashboard({ displayName, headingRef }) {
  return (
    <section className="dashboard-panel" aria-labelledby="dashboard-title">
      <p className="eyebrow">Private workspace</p>
      <h1 id="dashboard-title" ref={headingRef} tabIndex="-1">
        Today&apos;s list
      </h1>
      <p>
        Welcome back{displayName ? `, ${displayName}` : ''}. Your task
        workspace is ready for the active session.
      </p>
    </section>
  );
}

export default function App() {
  const [sessionState, setSessionState] = useState({
    status: 'resolving',
    data: null,
    error: '',
  });
  const [previewOpen, setPreviewOpen] = useState(false);
  const [isDark, setIsDark] = useState(false);
  const requestIdRef = useRef(0);
  const primaryHeadingRef = useRef(null);
  const previewHeadingRef = useRef(null);
  const headingFocusKey = `${sessionState.status}:${previewOpen}`;

  useEffect(() => {
    const controller = new AbortController();
    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;

    async function resolveSession() {
      try {
        const session = await getSession({
          signInOutcome: signInOutcomeFromLocation(),
          signal: controller.signal,
        });
        if (requestIdRef.current !== requestId) {
          return;
        }
        setSessionState({
          status: session.authenticated ? 'signed-in' : 'signed-out',
          data: session,
          error: '',
        });
      } catch {
        if (!controller.signal.aborted) {
          setSessionState({
            status: 'signed-out',
            data: {
              authenticated: false,
              sign_in_outcome: signInOutcomeFromLocation(),
            },
            error: 'Session is unavailable.',
          });
        }
      }
    }

    resolveSession();

    return () => {
      controller.abort();
    };
  }, []);

  useEffect(() => {
    const heading = previewOpen
      ? previewHeadingRef.current
      : primaryHeadingRef.current;
    if (heading) {
      heading.focus();
    }
  }, [headingFocusKey, previewOpen]);

  function clearActiveSession() {
    requestIdRef.current += 1;
    setPreviewOpen(false);
    setSessionState({
      status: 'signed-out',
      data: { authenticated: false },
      error: '',
    });
  }

  function handleLogout() {
    clearActiveSession();
  }

  function handlePreviewComplete(redirectTo) {
    setPreviewOpen(false);
    window.location.assign(redirectTo);
  }

  const isSignedIn = sessionState.status === 'signed-in';
  const displayName = sessionState.data?.display_name ?? 'Signed-in user';
  const incompleteReturn = (
    sessionState.data?.sign_in_outcome === 'incomplete'
    || sessionState.error !== ''
  );

  return (
    <div className={isDark ? 'app-shell theme-dark' : 'app-shell'}>
      <Masthead
        csrfProof={sessionState.data?.csrf_proof}
        displayName={displayName}
        isDark={isDark}
        isSignedIn={isSignedIn}
        onLogout={handleLogout}
        onToggleTheme={() => setIsDark((currentTheme) => !currentTheme)}
      />
      <main
        id="main-content"
        className="workspace"
        aria-busy={sessionState.status === 'resolving'}
      >
        {sessionState.status === 'resolving' ? (
          <section className="welcome-panel" aria-labelledby="loading-title">
            <p className="eyebrow">Private workspace</p>
            <h1 id="loading-title" ref={primaryHeadingRef} tabIndex="-1">
              Loading workspace
            </h1>
          </section>
        ) : null}

        {sessionState.status === 'signed-out' ? (
          <Welcome
            headingRef={primaryHeadingRef}
            incompleteReturn={incompleteReturn}
            isPreviewMode={previewModeEnabled()}
            onPreviewCancel={() => setPreviewOpen(false)}
            onPreviewComplete={handlePreviewComplete}
            previewHeadingRef={previewHeadingRef}
            onPreviewSignIn={() => setPreviewOpen(true)}
            previewOpen={previewOpen}
          />
        ) : null}

        {isSignedIn ? (
          <Dashboard displayName={displayName} headingRef={primaryHeadingRef} />
        ) : null}
      </main>
    </div>
  );
}
