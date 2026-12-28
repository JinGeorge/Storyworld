BEGIN;
CREATE TABLE runs (
    id uuid PRIMARY KEY,
    world_key text NOT NULL,
    initial_state jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- A run's sequence numbers order concurrent events within a time slot.
CREATE TABLE events (
    run_id uuid NOT NULL REFERENCES runs(id),
    seq bigint NOT NULL CHECK (seq > 0),
    story_date date NOT NULL,
    period text NOT NULL CHECK (period IN ('morning','afternoon','evening')),
    actor text NOT NULL,
    place text NOT NULL,
    outcome jsonb NOT NULL,
    PRIMARY KEY (run_id, seq)
);

CREATE TABLE causes (
    run_id uuid NOT NULL,
    effect bigint NOT NULL,
    cause bigint NOT NULL CHECK (cause < effect),
    PRIMARY KEY (run_id, effect, cause),
    FOREIGN KEY (run_id,effect) REFERENCES events(run_id,seq),
    FOREIGN KEY (run_id,cause) REFERENCES events(run_id,seq)
);

CREATE TABLE observations (
    run_id uuid NOT NULL,
    seq bigint NOT NULL,
    character_key text NOT NULL,
    perception text NOT NULL,
    PRIMARY KEY (run_id, character_key, seq),
    FOREIGN KEY (run_id,seq) REFERENCES events(run_id,seq)
);
COMMIT;
