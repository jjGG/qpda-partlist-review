-- The QPDA chapters of standards, their sections and the feature rows: one table per
-- tab-separated file in config/, named <table>.tsv.
--
-- qpdac loads every file into an in-memory SQLite database built from this schema and stops on
-- the first violation, naming the file and line. A file's header must list the table's columns
-- in this order; an empty cell is NULL. Row order in a file is the order of prompts, reports and
-- views. The tables are created, and shown in the viewer's Tables tab, in this order.
-- PSI terms are checked by qpdac against the vocabulary snapshots declared in sources.yaml.
-- `qpdac sync` checks every location against the chapter documents in config/standards/.

-- A chapter of standards comes from rOpenSci or QPDA (qp and sp). Its document in
-- config/standards/ has the chapter's intro under one ## heading, then one ### heading per section.
CREATE TABLE chapters (
  id TEXT PRIMARY KEY,                 -- e.g. general, qp or sp
  title TEXT NOT NULL,                 -- the ## heading of the document
  short_title TEXT NOT NULL,           -- tabs and headings; spelled out, no abbreviations
  prefix TEXT NOT NULL UNIQUE,         -- start of section ids and standard codes, e.g. G
  source TEXT NOT NULL CHECK (source IN ('rOpenSci', 'QPDA')),  -- for citation
  location TEXT NOT NULL               -- the ## heading's line, e.g. config/standards/general.md#L4
);

-- A section of a chapter: one ### heading, numbered in document order, e.g. G2 or QP3.
CREATE TABLE sections (
  id TEXT PRIMARY KEY,                 -- prefix and number, e.g. G2
  chapter TEXT NOT NULL REFERENCES chapters (id),
  title TEXT NOT NULL,                 -- the ### heading
  location TEXT NOT NULL               -- the heading's line
);

-- Every standard of every section, sub-items included, each judged Y, N or NA.
CREATE TABLE standards (
  code TEXT PRIMARY KEY,               -- e.g. G2.3a; starts with its section id
  section TEXT NOT NULL REFERENCES sections (id),
  label TEXT NOT NULL,                 -- short title
  location TEXT NOT NULL               -- the entry's line, e.g. config/standards/general.md#L60
);

-- A run: the sections of one chapter that one agent session reviews.
CREATE TABLE runs (
  id TEXT PRIMARY KEY,                 -- e.g. general_code; used in run folders
  chapter TEXT NOT NULL REFERENCES chapters (id),
  title TEXT NOT NULL                  -- e.g. G code
);

-- The sections of each run; every section is in exactly one run of its own chapter.
CREATE TABLE run_sections (
  run TEXT NOT NULL REFERENCES runs (id),
  section TEXT NOT NULL UNIQUE REFERENCES sections (id),
  PRIMARY KEY (run, section)
);

-- What a tool offers, per section; found or not found by the review, never scored.
CREATE TABLE features (
  section TEXT REFERENCES sections (id),
  id TEXT PRIMARY KEY,                 -- e.g. maxlfq
  label TEXT NOT NULL,                 -- exact label reports use
  description TEXT,                    -- what to look for
  class TEXT NOT NULL CHECK (class IN ('standard', 'disputed', 'unsafe')),
  caution TEXT,                        -- why the method is disputed or unsafe
  "references" TEXT,                   -- DOIs behind the caution, separated by semicolons
  prepaired_row TEXT,                  -- matching row of the PrePAIReD table, if any
  UNIQUE (section, label),
  CHECK ((class = 'standard') = (caution IS NULL))
);

-- Links from feature rows to PSI terms.
CREATE TABLE feature_terms (
  feature TEXT NOT NULL REFERENCES features (id),
  snapshot TEXT NOT NULL,              -- vocabulary id in sources.yaml
  term_id TEXT NOT NULL,               -- term in that snapshot
  relation TEXT NOT NULL CHECK (relation IN ('exact', 'narrower', 'broader', 'related')),
  PRIMARY KEY (feature, snapshot, term_id)
);

-- A tool may be compared in several sets. Only scheduling accepts the reserved name "all".
CREATE TABLE sets (
  id TEXT PRIMARY KEY NOT NULL CHECK (id <> 'all' AND id NOT GLOB '*[^a-z0-9_]*'),
  title TEXT NOT NULL,
  question TEXT NOT NULL,
  is_default TEXT NOT NULL CHECK (is_default IN ('0', '1'))
);
CREATE UNIQUE INDEX one_default ON sets (is_default) WHERE is_default = '1';

CREATE TABLE set_tools (
  set_id TEXT NOT NULL REFERENCES sets (id),
  tool TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('member', 'reference')),
  review_url TEXT CHECK (review_url LIKE 'https://%'),
  PRIMARY KEY (set_id, tool)
);

CREATE TABLE set_chapters (
  set_id TEXT NOT NULL REFERENCES sets (id),
  chapter TEXT NOT NULL REFERENCES chapters (id),
  PRIMARY KEY (set_id, chapter)
);

-- A blank tool applies to every member. Shared IDs can be used in several sets.
CREATE TABLE set_features (
  set_id TEXT NOT NULL REFERENCES sets (id),
  tool TEXT,
  feature TEXT NOT NULL REFERENCES features (id),
  FOREIGN KEY (set_id, tool) REFERENCES set_tools (set_id, tool)
);
CREATE UNIQUE INDEX feature_scope ON set_features (set_id, feature, COALESCE(tool, ''));
