export default function App() {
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
      </section>
    </main>
  );
}
