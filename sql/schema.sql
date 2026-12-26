-- PostgreSQL: the facts of the business. Rules that must never break live here as constraints.
DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technicians, customers CASCADE;

CREATE TABLE customers (
  id          text PRIMARY KEY,
  name        text NOT NULL,
  phone       text NOT NULL,
  address     text NOT NULL,
  language    text NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'hi')),
  do_not_call boolean NOT NULL DEFAULT false
);

CREATE TABLE technicians (
  id   text PRIMARY KEY,
  name text NOT NULL
);

CREATE TABLE visits (
  id           text PRIMARY KEY,
  customer_id  text NOT NULL REFERENCES customers(id),
  appliance    text NOT NULL,
  visit_date   date NOT NULL,
  booked_slot  text NOT NULL,               -- the slot before the call
  status       text NOT NULL DEFAULT 'booked' CHECK (status IN
               ('booked', 'confirmed', 'rescheduled', 'cancelled', 'postponed', 'needs_human')),
  problem      text,
  landmark     text
);

CREATE TABLE waiting_list (
  id              text PRIMARY KEY,
  customer_id     text NOT NULL REFERENCES customers(id),
  appliance       text NOT NULL,
  available_slots text[] NOT NULL,          -- slots the customer already said they are free in
  priority        integer NOT NULL DEFAULT 2, -- 1 = urgent, 2 = normal
  joined_at       timestamptz NOT NULL
);

-- Every answer to a call: the key pressed, a wrong key, speech, or no answer.
CREATE TABLE call_responses (
  id            bigserial PRIMARY KEY,
  run_id        text NOT NULL,
  visit_id      text NOT NULL REFERENCES visits(id),
  attempt       integer NOT NULL,
  response_type text NOT NULL CHECK (response_type IN
                ('confirm', 'cancel', 'reschedule', 'wrong_key', 'no_answer', 'speech')),
  raw_response  text,
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE schedule (
  id            bigserial PRIMARY KEY,
  technician_id text NOT NULL REFERENCES technicians(id),
  visit_date    date NOT NULL,
  slot          text NOT NULL CHECK (slot IN ('09:00-11:00', '11:00-13:00', '14:00-16:00', '16:00-18:00')),
  visit_id      text REFERENCES visits(id),
  waiting_id    text REFERENCES waiting_list(id),
  status        text NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'confirmed', 'on_hold', 'from_waiting_list')),
  reason        text NOT NULL DEFAULT 'Booked, not called yet',
  -- The rule from the brief: one technician can't be booked twice in the same slot.
  CONSTRAINT one_job_per_technician_slot UNIQUE (technician_id, visit_date, slot),
  CONSTRAINT one_slot_per_visit UNIQUE (visit_id),
  CONSTRAINT one_slot_per_waiting UNIQUE (waiting_id),
  -- Each row is either a booked visit or a waiting-list job, never both or neither.
  CONSTRAINT visit_or_waiting CHECK ((visit_id IS NULL) <> (waiting_id IS NULL))
);
