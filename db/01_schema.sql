CREATE TABLE employees (
    employee_id   text PRIMARY KEY CHECK (employee_id ~ '^E[0-9]{3}$'),
    full_name     text NOT NULL,
    job_title     text NOT NULL,
    department    text NOT NULL,
    location      text NOT NULL,
    joined_on     date NOT NULL,
    manager_id    text REFERENCES employees,
    access_role   text NOT NULL DEFAULT 'employee' CHECK (access_role IN ('employee', 'hr', 'it')),
    work_email    text NOT NULL,
    phone         text NOT NULL,
    pan           text NOT NULL,
    bank_account  text NOT NULL
);

CREATE TABLE leave_balances (
    employee_id text REFERENCES employees,
    leave_type  text CHECK (leave_type IN ('earned', 'casual', 'sick')),
    entitled    numeric(4,1) NOT NULL,
    used        numeric(4,1) NOT NULL DEFAULT 0,
    PRIMARY KEY (employee_id, leave_type),
    CHECK (used <= entitled)
);

CREATE TABLE leave_requests (
    request_id  serial PRIMARY KEY,
    employee_id text NOT NULL REFERENCES employees,
    leave_type  text NOT NULL,
    starts_on   date NOT NULL,
    ends_on     date NOT NULL,
    status      text NOT NULL CHECK (status IN ('pending', 'approved', 'rejected'))
);

CREATE TABLE assets (
    asset_tag   text PRIMARY KEY,
    employee_id text REFERENCES employees,
    kind        text NOT NULL,
    model       text NOT NULL,
    assigned_on date NOT NULL
);

CREATE TABLE tickets (
    ticket_id    serial PRIMARY KEY,
    requester_id text NOT NULL REFERENCES employees,
    category     text NOT NULL CHECK (category IN ('IT', 'HR')),
    priority     text NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
    summary      text NOT NULL,
    status       text NOT NULL DEFAULT 'open',
    created_at   timestamptz NOT NULL DEFAULT now()
);
ALTER SEQUENCE tickets_ticket_id_seq RESTART WITH 1042;
