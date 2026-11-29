-- ============================================================
-- schema.sql — SQLite Database Schema
-- Autonomous AI Job Application Agent
-- ============================================================
-- This file defines the structure of all 4 database tables.
-- It is executed ONCE when the agent runs for the first time.
-- "IF NOT EXISTS" means it's safe to run again — no data lost.
--
-- To view this database visually, install:
--   DB Browser for SQLite: https://sqlitebrowser.org/
-- ============================================================

-- ── Enable Foreign Key Enforcement ─────────────────────────
-- SQLite disables foreign keys by default. This turns it on.
PRAGMA foreign_keys = ON;

-- ── Enable WAL mode for better concurrent access ───────────
-- WAL = Write-Ahead Logging. Allows Flask dashboard to READ
-- the database while the agent is WRITING to it simultaneously.
PRAGMA journal_mode = WAL;


-- ============================================================
-- TABLE 1: applications
-- ============================================================
-- PURPOSE: Tracks every job listing the agent discovers.
--          One row per job. The job_hash guarantees we NEVER
--          process the same job URL twice, across all sessions.
--
-- STATUS VALUES:
--   'new'             → Scraped, filtered, and scored. Not acted on yet.
--   'applied'         → Successfully submitted via Playwright automation.
--   'email_sent'      → Cold email dispatched to HR contact.
--   'failed'          → Application or email attempt failed (see notes).
--   'manual_required' → Portal requires manual CAPTCHA or login.
--   'skipped'         → Score below threshold or blacklisted.
-- ============================================================
CREATE TABLE IF NOT EXISTS applications (
    -- Primary Key: auto-incrementing integer ID
    id              INTEGER PRIMARY KEY AUTOINCREMENT,

    -- SHA-256 hash of the job URL (first 16 chars).
    -- UNIQUE ensures the same job is never stored twice.
    -- NOT NULL ensures every record has a deduplication key.
    job_hash        TEXT    NOT NULL UNIQUE,

    -- The full URL of the job posting.
    job_url         TEXT    NOT NULL,

    -- Job title as scraped (e.g. "Junior ML Engineer")
    job_title       TEXT    NOT NULL DEFAULT '',

    -- Company name (e.g. "Google", "Infosys")
    company         TEXT    NOT NULL DEFAULT '',

    -- Job location (e.g. "Remote", "Hyderabad", "Bangalore")
    location        TEXT    NOT NULL DEFAULT '',

    -- Source portal (e.g. "remoteok", "internshala", "linkedin")
    portal          TEXT    NOT NULL DEFAULT '',

    -- Full job description text — used by Gemini for scoring
    job_description TEXT    DEFAULT '',

    -- Current workflow status (see STATUS VALUES above)
    status          TEXT    NOT NULL DEFAULT 'new',

    -- Date the application was submitted (YYYY-MM-DD format)
    -- NULL means not yet applied.
    applied_date    TEXT    DEFAULT NULL,

    -- HR/recruiter email discovered by email_finder.py
    -- NULL means no email found yet.
    hr_email        TEXT    DEFAULT NULL,

    -- Boolean flag: 1 = cold email was sent, 0 = not sent
    email_sent      INTEGER NOT NULL DEFAULT 0,

    -- Gemini relevance score from 0.0 to 10.0
    -- NULL means job has not been scored yet.
    relevance_score REAL    DEFAULT NULL,

    -- Free-text field for error messages, rejection notes, etc.
    notes           TEXT    DEFAULT '',

    -- ISO 8601 timestamp when this record was created.
    -- DEFAULT CURRENT_TIMESTAMP = SQLite automatically fills this.
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Index on job_hash for ultra-fast duplicate checking
-- (The filter_node checks thousands of hashes — this is critical)
CREATE INDEX IF NOT EXISTS idx_applications_hash
    ON applications(job_hash);

-- Index on status for fast dashboard queries
CREATE INDEX IF NOT EXISTS idx_applications_status
    ON applications(status);

-- Index on applied_date for daily stats queries
CREATE INDEX IF NOT EXISTS idx_applications_date
    ON applications(applied_date);


-- ============================================================
-- TABLE 2: hr_contacts
-- ============================================================
-- PURPOSE: Caches recruiter/HR email addresses discovered by
--          the email_finder tool. Prevents repeated lookups
--          for the same company. Used by hr_drip_node.
-- ============================================================
CREATE TABLE IF NOT EXISTS hr_contacts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,

    -- Company name (e.g. "Swiggy")
    company         TEXT    NOT NULL DEFAULT '',

    -- Company email domain (e.g. "swiggy.com")
    -- Used for email pattern generation (hr@swiggy.com, etc.)
    company_domain  TEXT    NOT NULL DEFAULT '',

    -- HR person's name (if discovered)
    hr_name         TEXT    DEFAULT '',

    -- The discovered or generated HR email address
    hr_email        TEXT    NOT NULL,

    -- Where we found this email: 'pattern', 'linkedin', 'api', 'manual'
    source          TEXT    DEFAULT 'pattern',

    -- 1 = MX record check passed (email domain is valid)
    -- 0 = not yet validated
    verified        INTEGER NOT NULL DEFAULT 0,

    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),

    -- Composite UNIQUE constraint: same email can't be stored
    -- twice for the same company domain. Prevents duplicates
    -- even if the company name is spelled slightly differently.
    UNIQUE(company_domain, hr_email)
);

CREATE INDEX IF NOT EXISTS idx_hr_contacts_domain
    ON hr_contacts(company_domain);


-- ============================================================
-- TABLE 3: daily_stats
-- ============================================================
-- PURPOSE: Stores one summary row per day's pipeline run.
--          Powers the dashboard metric cards and trend charts.
--          The daily HTML report is generated from this table.
-- ============================================================
CREATE TABLE IF NOT EXISTS daily_stats (
    -- The run date is the PRIMARY KEY — one row per calendar day.
    -- Format: 'YYYY-MM-DD' (e.g. '2026-11-15')
    date            TEXT    PRIMARY KEY,

    -- How many jobs were scraped across all portals today
    total_scraped   INTEGER NOT NULL DEFAULT 0,

    -- How many NEW jobs passed the filter (not seen before)
    total_new       INTEGER NOT NULL DEFAULT 0,

    -- How many jobs scored above the threshold
    total_scored    INTEGER NOT NULL DEFAULT 0,

    -- How many Playwright applications were submitted
    total_applied   INTEGER NOT NULL DEFAULT 0,

    -- How many cold emails were sent today
    total_emailed   INTEGER NOT NULL DEFAULT 0,

    -- How many drip outreach emails were sent today
    total_dripped   INTEGER NOT NULL DEFAULT 0,

    -- How many apply/email attempts failed
    total_failed    INTEGER NOT NULL DEFAULT 0,

    -- Total pipeline execution time in seconds
    run_time_seconds REAL   DEFAULT 0.0,

    -- Timestamp when this day's run was recorded
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);


-- ============================================================
-- TABLE 4: drip_outreach
-- ============================================================
-- PURPOSE: Manages the HR cold-outreach drip campaign.
--          Tracks which recruiters have been contacted so
--          we NEVER email the same person twice.
--
-- DRIP CAMPAIGN: Instead of emailing 50 people at once
--   (which triggers spam filters), we contact 5-10 per day
--   in a "drip" sequence. This table is the queue.
-- ============================================================
CREATE TABLE IF NOT EXISTS drip_outreach (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,

    -- HR person's email — UNIQUE prevents duplicate entries
    email           TEXT    NOT NULL UNIQUE,

    -- HR person's name (for personalisation in email body)
    name            TEXT    DEFAULT '',

    -- Company name
    company         TEXT    DEFAULT '',

    -- Job title or HR designation
    designation     TEXT    DEFAULT '',

    -- Date the email was sent (NULL = not yet sent)
    sent_date       TEXT    DEFAULT NULL,

    -- 'pending' → in queue, not yet sent
    -- 'sent'    → email dispatched
    -- 'replied' → they replied! (detected by IMAP monitor)
    -- 'bounced' → email bounced back
    -- 'opted_out' → asked to not be contacted
    status          TEXT    NOT NULL DEFAULT 'pending',

    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_drip_status
    ON drip_outreach(status);

CREATE INDEX IF NOT EXISTS idx_drip_sent_date
    ON drip_outreach(sent_date);
