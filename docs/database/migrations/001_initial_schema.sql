-- 001_initial_schema.sql
-- Smart Campus Assistant (Neon Postgres 16)
-- Forward-only. Do not rewrite after apply; add a new migration.
-- Assumes DATABASE_URL points to a Postgres database with sslmode=require.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto; -- for gen_random_uuid()

-- Users (auth identity)
CREATE TABLE IF NOT EXISTS users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text NOT NULL,
  password_hash text NOT NULL,
  name text NOT NULL,
  is_demo boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT users_email_not_blank CHECK (length(trim(email)) > 3)
);
CREATE UNIQUE INDEX IF NOT EXISTS users_email_lc_uq ON users (lower(email));

-- Profiles (1:1)
CREATE TABLE IF NOT EXISTS profiles (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  year smallint NULL CHECK (year IS NULL OR year BETWEEN 1 AND 8),
  department text NULL,
  bio text NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- Canonical skills
CREATE TABLE IF NOT EXISTS skills (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_name text NOT NULL,
  normalized_name text NOT NULL,
  category text NULL,
  is_sample boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT skills_canonical_name_uq UNIQUE (canonical_name),
  CONSTRAINT skills_normalized_name_uq UNIQUE (normalized_name)
);

CREATE TABLE IF NOT EXISTS skill_aliases (
  alias_normalized text PRIMARY KEY,
  skill_id uuid NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS user_skills (
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  skill_id uuid NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
  proficiency smallint NULL CHECK (proficiency IS NULL OR proficiency BETWEEN 1 AND 5),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, skill_id)
);
CREATE INDEX IF NOT EXISTS user_skills_skill_id_idx ON user_skills (skill_id);

CREATE TABLE IF NOT EXISTS user_interests (
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  interest text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, interest),
  CONSTRAINT user_interests_interest_not_blank CHECK (length(trim(interest)) > 0)
);

-- Events catalogue
CREATE TABLE IF NOT EXISTS events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  event_type text NOT NULL CHECK (event_type IN ('workshop','hackathon','seminar','club','career','competition','other')),
  description text NULL,
  location text NULL,
  starts_at timestamptz NOT NULL,
  ends_at timestamptz NULL,
  registration_deadline timestamptz NULL,
  organizer text NULL,
  tags text[] NOT NULL DEFAULT '{}',
  is_sample boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS events_registration_deadline_idx ON events (registration_deadline);

CREATE TABLE IF NOT EXISTS event_required_skills (
  event_id uuid NOT NULL REFERENCES events(id) ON DELETE CASCADE,
  skill_id uuid NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
  PRIMARY KEY (event_id, skill_id)
);
CREATE INDEX IF NOT EXISTS event_required_skills_skill_id_idx ON event_required_skills (skill_id);

-- Opportunities catalogue
CREATE TABLE IF NOT EXISTS opportunities (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('internship','competition','scholarship','project')),
  description text NULL,
  organization text NULL,
  deadline_at timestamptz NULL,
  url text NULL,
  tags text[] NOT NULL DEFAULT '{}',
  is_sample boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS opportunities_kind_deadline_idx ON opportunities (kind, deadline_at);

CREATE TABLE IF NOT EXISTS opportunity_required_skills (
  opportunity_id uuid NOT NULL REFERENCES opportunities(id) ON DELETE CASCADE,
  skill_id uuid NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
  PRIMARY KEY (opportunity_id, skill_id)
);
CREATE INDEX IF NOT EXISTS opportunity_required_skills_skill_id_idx ON opportunity_required_skills (skill_id);

-- Registrations (polymorphic source validated by service layer)
CREATE TABLE IF NOT EXISTS registrations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  source_type text NOT NULL CHECK (source_type IN ('event','opportunity')),
  source_id uuid NOT NULL,
  status text NOT NULL DEFAULT 'registered' CHECK (status IN ('registered','tracked','cancelled')),
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT registrations_user_source_uq UNIQUE (user_id, source_type, source_id)
);
CREATE INDEX IF NOT EXISTS registrations_user_created_idx ON registrations (user_id, created_at DESC);

-- Deadlines (urgency computed on read; no urgency column)
CREATE TABLE IF NOT EXISTS deadlines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title text NOT NULL,
  type text NOT NULL CHECK (type IN ('assignment','exam','application','registration')),
  due_at timestamptz NOT NULL,
  source_type text NULL CHECK (source_type IS NULL OR source_type IN ('event','opportunity','manual','seed')),
  source_id uuid NULL,
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','done','cancelled')),
  course_code text NULL,
  notes text NULL,
  is_sample boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT deadlines_source_pair_chk CHECK (
    (source_type IS NULL AND source_id IS NULL) OR
    (source_type IS NOT NULL AND source_id IS NOT NULL)
  )
);
CREATE INDEX IF NOT EXISTS deadlines_user_due_idx ON deadlines (user_id, due_at ASC);
CREATE INDEX IF NOT EXISTS deadlines_user_status_due_idx ON deadlines (user_id, status, due_at ASC);
CREATE UNIQUE INDEX IF NOT EXISTS deadlines_user_source_uq
  ON deadlines (user_id, source_type, source_id)
  WHERE source_type IS NOT NULL AND source_id IS NOT NULL;

-- Synthetic personas for team formation
CREATE TABLE IF NOT EXISTS personas (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  summary text NULL,
  year smallint NULL CHECK (year IS NULL OR year BETWEEN 1 AND 8),
  department text NULL,
  is_sample boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS persona_skills (
  persona_id uuid NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
  skill_id uuid NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
  PRIMARY KEY (persona_id, skill_id)
);
CREATE INDEX IF NOT EXISTS persona_skills_skill_id_idx ON persona_skills (skill_id);

-- Optional assistant cache (safe to omit; in-memory cache also acceptable)
CREATE TABLE IF NOT EXISTS assistant_request_cache (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  question_hash text NOT NULL,
  question_text text NOT NULL,
  response_json jsonb NOT NULL,
  mode text NOT NULL CHECK (mode IN ('live','fallback','cached')),
  provider_request_id text NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  CONSTRAINT assistant_cache_user_hash_uq UNIQUE (user_id, question_hash)
);
CREATE INDEX IF NOT EXISTS assistant_cache_expires_idx ON assistant_request_cache (expires_at);

COMMIT;
