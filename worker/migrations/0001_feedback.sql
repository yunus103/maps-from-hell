-- Player feedback from the in-game form. No IP addresses or other identifiers are stored.
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 2000),
  contact TEXT CHECK (contact IS NULL OR length(contact) <= 200),
  build TEXT,
  lang TEXT,
  device TEXT,
  page TEXT
);

CREATE INDEX IF NOT EXISTS feedback_created_at ON feedback (created_at);
