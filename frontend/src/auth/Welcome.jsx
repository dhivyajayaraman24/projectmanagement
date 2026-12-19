import PreviewLogin from './PreviewLogin.jsx';

export default function Welcome({
  headingRef,
  incompleteReturn,
  isPreviewMode,
  onPreviewCancel,
  onPreviewComplete,
  onPreviewSignIn,
  previewHeadingRef,
  previewOpen,
}) {
  function handleSignIn(event) {
    if (!isPreviewMode) {
      return;
    }

    event.preventDefault();
    onPreviewSignIn();
  }

  return (
    <section className="welcome-panel" aria-labelledby="welcome-title">
      <p className="eyebrow">Private workspace</p>
      <h1 id="welcome-title" ref={headingRef} tabIndex="-1">
        Welcome to To-Do List Tracker
      </h1>
      <p className="welcome-copy">
        Sign in through the app-owned authentication adapter. Your identity
        provider handles the redirect and callback while this app keeps task
        data private to your active session.
      </p>

      {incompleteReturn ? (
        <p className="signin-alert" role="alert">
          Sign-in didn&apos;t complete. Please try again.
        </p>
      ) : null}

      {previewOpen ? (
        <PreviewLogin
          headingRef={previewHeadingRef}
          onCancel={onPreviewCancel}
          onComplete={onPreviewComplete}
        />
      ) : (
        <a className="primary-action" href="/auth/login" onClick={handleSignIn}>
          Sign in
        </a>
      )}
    </section>
  );
}
