-- Synthetic-only trial runs; never joins real evidence or AI result tables.
CREATE TABLE hackathon_trials (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 actor_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
 state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','working','review','approved','rejected','sending','sent','send_uncertain','failed','blocked')),
 capture_job_id uuid REFERENCES comment_ingestion_jobs(id) ON DELETE SET NULL,
 capture_summary jsonb NOT NULL DEFAULT '{}' CHECK(jsonb_typeof(capture_summary)='object'),
 step integer NOT NULL DEFAULT -1 CHECK(step BETWEEN -2 AND 4),
 items jsonb NOT NULL DEFAULT '[]' CHECK(jsonb_typeof(items)='array' AND jsonb_array_length(items)<=4),
 reports jsonb NOT NULL DEFAULT '[]' CHECK(jsonb_typeof(reports)='array' AND jsonb_array_length(reports)<=10),
 revision integer NOT NULL DEFAULT 1 CHECK(revision BETWEEN 1 AND 10),
 review_note text NOT NULL DEFAULT '' CHECK(length(review_note)<=4000),
 approved_sha text CHECK(approved_sha ~ '^[0-9a-f]{64}$'),
 approved_recipient text,
 approved_at timestamptz,
 sent_at timestamptz,
 message_id text,
 error text,
 available_at timestamptz NOT NULL DEFAULT now(),
 claimed_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK ((approved_sha IS NULL)=(approved_recipient IS NULL)),
 CHECK ((approved_sha IS NULL)=(approved_at IS NULL)),
 CHECK (state NOT IN ('approved','sending','sent','send_uncertain') OR approved_sha IS NOT NULL),
 CHECK (state<>'sent' OR sent_at IS NOT NULL)
);
CREATE UNIQUE INDEX hackathon_trials_open_workspace ON hackathon_trials(workspace_id)
 WHERE state IN ('queued','working','review','approved','sending','send_uncertain','blocked');
CREATE INDEX hackathon_trials_ready ON hackathon_trials(available_at,id) WHERE state='queued';
CREATE INDEX hackathon_trials_history ON hackathon_trials(workspace_id,created_at DESC,id);
