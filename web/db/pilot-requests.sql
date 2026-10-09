-- Run once in the Neon SQL editor before the form goes live.
CREATE TABLE IF NOT EXISTS pilot_requests (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email text NOT NULL UNIQUE,
  company text NOT NULL,
  checks text[] NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
