-- Run in the Neon SQL editor before the form goes live, and again after pulling changes: every statement is safe to
-- repeat, and later ones upgrade a table made from an earlier version of this file.
CREATE TABLE IF NOT EXISTS pilot_requests (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email text NOT NULL,
  company text NOT NULL,
  checks text[] NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 2026-10-09: one request per address; the form's ON CONFLICT (email) needs it. On a table that already holds the
-- same address twice this fails instead of guessing which request to drop. List them, delete by hand, run again:
--   SELECT email, array_agg(id ORDER BY id) FROM pilot_requests GROUP BY email HAVING count(*) > 1;
CREATE UNIQUE INDEX IF NOT EXISTS pilot_requests_email ON pilot_requests (email);
