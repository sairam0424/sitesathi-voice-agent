CREATE TABLE assets (
    tag TEXT PRIMARY KEY,
    name TEXT,
    family TEXT
);

CREATE TABLE kb_docs (
    cite TEXT PRIMARY KEY,
    kind TEXT,
    title TEXT,
    body TEXT,
    family TEXT,
    fault_type TEXT
);

CREATE VIRTUAL TABLE kb_fts USING fts5(cite, title, body);

CREATE TABLE drafts (
    draft_id TEXT PRIMARY KEY,
    session_id TEXT,
    asset_tag TEXT,
    fault_summary_en TEXT,
    priority TEXT,
    status TEXT,
    confirmed INTEGER DEFAULT 0,
    confirmed_via TEXT
);

CREATE TABLE work_orders (
    wo_id INTEGER PRIMARY KEY AUTOINCREMENT,
    draft_id TEXT UNIQUE,
    session_id TEXT,
    asset_tag TEXT,
    fault_summary_en TEXT,
    priority TEXT,
    status TEXT
);
