CREATE TABLE IF NOT EXISTS task (
    id BIGSERIAL PRIMARY KEY,
    owner_issuer TEXT NOT NULL,
    owner_subject TEXT NOT NULL,
    title TEXT NOT NULL CHECK (length(btrim(title)) > 0),
    description TEXT NULL,
    due_date DATE NULL,
    priority TEXT NOT NULL CHECK (priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL CHECK (status IN ('Pending', 'Completed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_task_owner_listing
ON task (owner_issuer, owner_subject, id);
