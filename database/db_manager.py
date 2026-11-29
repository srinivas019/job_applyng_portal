"""
database/db_manager.py — Centralized Database Access Layer
===========================================================
Purpose:
    This is the ONLY module in the entire project that talks directly
    to SQLite. All agent nodes import and use functions from here.

Design Pattern:
    Repository Pattern — hides all SQL behind clean Python functions.
    Agent nodes never write raw SQL; they call functions like:
        db.save_job(job_data)
        db.get_jobs_by_status("applied")
        db.update_job_status(job_hash, "email_sent")

Why this matters:
    If we ever switch from SQLite to PostgreSQL, we only change THIS file.
    Every other module continues working without modification.

Thread Safety:
    SQLite has limitations with multi-threading. We use:
    - check_same_thread=False for Flask dashboard read access
    - A threading.Lock() to prevent write conflicts
    - context managers (with sqlite3.connect()) for auto-close

Usage:
    from database.db_manager import DatabaseManager
    db = DatabaseManager()

    # Save a new job
    db.save_job({
        "job_hash": "abc123",
        "job_url": "https://remoteok.com/job/123",
        "job_title": "ML Engineer",
        "company": "Startup X",
        "portal": "remoteok"
    })

    # Check if a job already exists (deduplication)
    if db.job_exists("abc123"):
        print("Already seen this job!")
"""

import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import date, datetime

from config import cfg
from logger import get_logger

# Module-level logger — appears as "database.db_manager" in log file
log = get_logger(__name__)


class DatabaseManager:
    """
    Manages all SQLite database operations for the agent.

    Provides CRUD (Create, Read, Update, Delete) operations for
    all four database tables. Handles connection lifecycle,
    error handling, and thread safety internally.

    Attributes:
        db_path (Path): Absolute path to the SQLite .db file.
        _lock (threading.Lock): Prevents concurrent write conflicts.
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize the DatabaseManager and ensure schema is applied.

        Args:
            db_path: Optional custom database path. Defaults to cfg.DB_PATH.
                     Useful for testing with a temporary test database.
        """
        self.db_path = db_path or cfg.DB_PATH
        self._lock = threading.Lock()

        # Ensure the directory containing the database file exists.
        # E.g., creates "data/" if it doesn't exist.
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Apply schema on first run (creates tables if they don't exist).
        self._init_schema()
        log.info("DatabaseManager initialized → %s", self.db_path)

    # ── Connection Management ───────────────────────────────────────────────

    def _get_connection(self) -> sqlite3.Connection:
        """
        Creates and returns a new SQLite connection.

        Connection settings:
        - check_same_thread=False: Allows Flask to read from a different thread.
        - Row factory: Makes each row behave like a dict (row["column_name"]).
        - WAL mode: Allows concurrent reads during writes.

        Returns:
            sqlite3.Connection: Configured database connection.
        """
        conn = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,  # Required for Flask dashboard access
            timeout=30,               # Wait up to 30s if DB is locked
        )
        # Row factory: allows accessing columns by name (not just index)
        # Without this: row[0], row[1]  — confusing!
        # With this:    row["job_title"] — clear and readable!
        conn.row_factory = sqlite3.Row

        # Enable foreign key support and WAL mode for performance
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_schema(self) -> None:
        """
        Reads schema.sql and executes it to create all 4 tables.

        Uses executescript() which can run multiple SQL statements at once.
        'IF NOT EXISTS' in the SQL means this is safe to call repeatedly —
        it will never drop or alter existing tables and data.

        Raises:
            SystemExit: If schema.sql is missing or SQL is invalid.
                        This is a fatal error — the agent cannot run.
        """
        # Build path to schema.sql relative to this file's location
        schema_path = Path(__file__).parent / "schema.sql"

        if not schema_path.exists():
            log.critical("❌ schema.sql not found at: %s", schema_path)
            raise FileNotFoundError(f"Database schema file missing: {schema_path}")

        # Read the SQL file content as a string
        schema_sql = schema_path.read_text(encoding="utf-8")

        try:
            with self._get_connection() as conn:
                # executescript() runs multiple SQL statements from a string
                conn.executescript(schema_sql)
                conn.commit()
            log.info("✅ Database schema applied successfully.")
        except sqlite3.Error as e:
            log.critical("❌ Failed to initialize database schema: %s", e)
            raise

    # ── Generic Query Helpers ───────────────────────────────────────────────

    def _execute(
        self,
        sql: str,
        params: tuple = (),
        commit: bool = True,
    ) -> Optional[sqlite3.Cursor]:
        """
        Executes a single SQL statement safely.

        This is the core method used by all write operations.
        It handles:
        - Thread locking (prevents concurrent write conflicts)
        - Exception catching (IntegrityError for duplicate UNIQUE values)
        - Automatic commit or rollback

        Args:
            sql:    SQL statement string with ? placeholders.
            params: Tuple of values to safely substitute for ? placeholders.
                    NEVER use f-strings or .format() in SQL — that's SQL injection!
            commit: Whether to commit after execution (True for writes).

        Returns:
            sqlite3.Cursor on success, None on error.
        """
        with self._lock:  # Only one thread writes at a time
            try:
                conn = self._get_connection()
                cursor = conn.execute(sql, params)
                if commit:
                    conn.commit()
                return cursor
            except sqlite3.IntegrityError as e:
                # IntegrityError = UNIQUE constraint violated = duplicate record
                log.debug("Duplicate record skipped (IntegrityError): %s", e)
                conn.rollback()
                return None
            except sqlite3.Error as e:
                log.error("Database write error: %s | SQL: %s", e, sql[:80])
                conn.rollback()
                return None
            finally:
                # Always close the connection, even if an error occurred
                conn.close()

    def _fetchall(self, sql: str, params: tuple = ()) -> List[Dict]:
        """
        Executes a SELECT query and returns all rows as a list of dicts.

        Args:
            sql:    SELECT SQL statement with ? placeholders.
            params: Tuple of parameter values.

        Returns:
            List of dicts (one dict per row). Empty list on error.
        """
        try:
            conn = self._get_connection()
            cursor = conn.execute(sql, params)
            # dict(row) converts sqlite3.Row → plain Python dict
            rows = [dict(row) for row in cursor.fetchall()]
            return rows
        except sqlite3.Error as e:
            log.error("Database read error: %s | SQL: %s", e, sql[:80])
            return []
        finally:
            conn.close()

    def _fetchone(self, sql: str, params: tuple = ()) -> Optional[Dict]:
        """
        Executes a SELECT and returns a single row as a dict (or None).

        Args:
            sql:    SELECT SQL with ? placeholders.
            params: Parameter values tuple.

        Returns:
            Dict on success, None if no row found or on error.
        """
        try:
            conn = self._get_connection()
            cursor = conn.execute(sql, params)
            row = cursor.fetchone()
            return dict(row) if row else None
        except sqlite3.Error as e:
            log.error("Database read error: %s", e)
            return None
        finally:
            conn.close()

    # ══════════════════════════════════════════════════════════════════════
    # TABLE 1: applications — CRUD Operations
    # ══════════════════════════════════════════════════════════════════════

    def job_exists(self, job_hash: str) -> bool:
        """
        Checks if a job hash is already in the database.

        This is the deduplication guard called by filter_node.py.
        Uses an indexed column (job_hash) for sub-millisecond lookups.

        Args:
            job_hash: SHA-256[:16] hash of the job URL.

        Returns:
            True if job already exists, False if it's new.

        Example:
            if db.job_exists("a1b2c3d4e5f6a1b2"):
                continue  # Skip this job, already processed
        """
        result = self._fetchone(
            "SELECT 1 FROM applications WHERE job_hash = ? LIMIT 1",
            (job_hash,)
        )
        return result is not None

    def save_job(self, job: Dict[str, Any]) -> bool:
        """
        Inserts a new job listing into the applications table.

        Uses INSERT OR IGNORE so that if the job_hash already exists
        (race condition), it silently skips without raising an error.

        Args:
            job: Dict containing job data. Required keys:
                 - job_hash (str): SHA-256[:16] of the URL
                 - job_url (str): Full URL
                 - job_title (str): Job title
                 - company (str): Company name
                 - portal (str): Source portal name
                 Optional keys:
                 - location, job_description, relevance_score, notes

        Returns:
            True if inserted successfully, False if skipped (duplicate).
        """
        cursor = self._execute(
            """
            INSERT OR IGNORE INTO applications
                (job_hash, job_url, job_title, company, location, portal,
                 job_description, status, relevance_score, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)
            """,
            (
                job.get("job_hash", ""),
                job.get("job_url", ""),
                job.get("job_title", ""),
                job.get("company", ""),
                job.get("location", ""),
                job.get("portal", ""),
                job.get("job_description", ""),
                job.get("relevance_score"),
                job.get("notes", ""),
            )
        )
        # rowcount=1 means a row was inserted. rowcount=0 means skipped.
        success = cursor is not None and cursor.rowcount > 0
        if success:
            log.debug("💾 Saved job: [%s] %s @ %s", job.get("portal"), job.get("job_title"), job.get("company"))
        return success

    def save_jobs_batch(self, jobs: List[Dict[str, Any]]) -> int:
        """
        Inserts multiple jobs at once using executemany() for efficiency.

        Much faster than calling save_job() in a loop for large batches.

        Args:
            jobs: List of job dicts (same structure as save_job).

        Returns:
            Number of jobs successfully inserted (duplicates not counted).
        """
        if not jobs:
            return 0

        rows = [
            (
                j.get("job_hash", ""),
                j.get("job_url", ""),
                j.get("job_title", ""),
                j.get("company", ""),
                j.get("location", ""),
                j.get("portal", ""),
                j.get("job_description", ""),
                j.get("relevance_score"),
                j.get("notes", ""),
            )
            for j in jobs
        ]

        with self._lock:
            try:
                conn = self._get_connection()
                cursor = conn.executemany(
                    """
                    INSERT OR IGNORE INTO applications
                        (job_hash, job_url, job_title, company, location, portal,
                         job_description, status, relevance_score, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)
                    """,
                    rows
                )
                conn.commit()
                inserted = cursor.rowcount
                log.info("💾 Batch saved %d/%d new jobs.", inserted, len(jobs))
                return inserted
            except sqlite3.Error as e:
                log.error("Batch insert failed: %s", e)
                conn.rollback()
                return 0
            finally:
                conn.close()

    def update_job_status(
        self,
        job_hash: str,
        status: str,
        hr_email: Optional[str] = None,
        notes: Optional[str] = None,
        applied_date: Optional[str] = None,
        relevance_score: Optional[float] = None,
    ) -> bool:
        """
        Updates the status and optional fields of an existing job record.

        Called by:
        - apply_node.py: Updates status to 'applied' or 'failed'
        - email_node.py: Sets email_sent=1 and status='email_sent'
        - score_node.py: Sets relevance_score

        Args:
            job_hash:        SHA-256[:16] hash of the job URL.
            status:          New status ('applied', 'email_sent', 'failed', etc.)
            hr_email:        Optional HR email to record.
            notes:           Optional note (e.g. error message, rejection reason).
            applied_date:    Date of application (defaults to today).
            relevance_score: LLM score (0.0 to 10.0).

        Returns:
            True if the record was updated, False if not found or error.
        """
        # Set applied_date to today if status is 'applied' and no date given
        if status in ("applied", "email_sent") and applied_date is None:
            applied_date = date.today().isoformat()

        email_sent_flag = 1 if status == "email_sent" else 0

        cursor = self._execute(
            """
            UPDATE applications
            SET status          = ?,
                hr_email        = COALESCE(?, hr_email),
                notes           = COALESCE(?, notes),
                applied_date    = COALESCE(?, applied_date),
                relevance_score = COALESCE(?, relevance_score),
                email_sent      = MAX(email_sent, ?)
            WHERE job_hash = ?
            """,
            (status, hr_email, notes, applied_date,
             relevance_score, email_sent_flag, job_hash)
        )
        success = cursor is not None and cursor.rowcount > 0
        if success:
            log.debug("✏️  Updated job %s → status='%s'", job_hash[:8], status)
        return success

    def get_jobs_by_status(self, status: str) -> List[Dict]:
        """
        Returns all jobs with a given status value.

        Used by the Flask dashboard to display job lists
        and by report_node to generate daily summaries.

        Args:
            status: One of 'new', 'applied', 'email_sent', 'failed',
                    'manual_required', 'skipped'.

        Returns:
            List of job dicts, ordered newest first.
        """
        return self._fetchall(
            """
            SELECT * FROM applications
            WHERE status = ?
            ORDER BY created_at DESC
            """,
            (status,)
        )

    def get_all_job_hashes(self) -> set:
        """
        Returns ALL job hashes as a Python set for O(1) lookup speed.

        Called by filter_node.py to load existing hashes into memory
        once at the start of a run, then checks happen in RAM —
        much faster than querying the database for every single job.

        Returns:
            Set of job_hash strings (e.g. {"a1b2c3d4...", "e5f6g7h8..."})
        """
        rows = self._fetchall("SELECT job_hash FROM applications")
        return {row["job_hash"] for row in rows}

    def get_jobs_for_dashboard(self, limit: int = 100) -> List[Dict]:
        """
        Returns jobs for the dashboard jobs table, with selected columns.

        Args:
            limit: Max number of jobs to return (default 100 for performance).

        Returns:
            List of dicts with key job fields only.
        """
        return self._fetchall(
            """
            SELECT
                id, job_title, company, location, portal, job_url, status,
                relevance_score, applied_date, email_sent, created_at
            FROM applications
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,)
        )

    def get_job_by_id(self, job_id: int) -> Optional[Dict]:
        """Returns a single job record by its primary key ID."""
        return self._fetchone(
            "SELECT * FROM applications WHERE id = ? LIMIT 1",
            (job_id,)
        )

    # ══════════════════════════════════════════════════════════════════════
    # TABLE 2: hr_contacts — CRUD Operations
    # ══════════════════════════════════════════════════════════════════════

    def save_hr_contact(self, contact: Dict[str, Any]) -> bool:
        """
        Saves a discovered HR contact to the hr_contacts table.

        Uses INSERT OR IGNORE to skip duplicates silently.
        The UNIQUE(company_domain, hr_email) constraint in schema.sql
        prevents the same email from being stored twice.

        Args:
            contact: Dict with keys:
                     - company (str)
                     - company_domain (str): e.g. "swiggy.com"
                     - hr_email (str)
                     - hr_name (str, optional)
                     - source (str): 'pattern', 'api', 'manual'
                     - verified (int): 0 or 1

        Returns:
            True if inserted, False if duplicate or error.
        """
        cursor = self._execute(
            """
            INSERT OR IGNORE INTO hr_contacts
                (company, company_domain, hr_email, hr_name, source, verified)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                contact.get("company", ""),
                contact.get("company_domain", ""),
                contact.get("hr_email", ""),
                contact.get("hr_name", ""),
                contact.get("source", "pattern"),
                contact.get("verified", 0),
            )
        )
        return cursor is not None and cursor.rowcount > 0

    def get_hr_contacts_by_domain(self, domain: str) -> List[Dict]:
        """
        Retrieves cached HR contacts for a company domain.

        Called by email_node.py before attempting to discover a new email —
        if we already have one cached, we skip the discovery step.

        Args:
            domain: Company domain e.g. "swiggy.com"

        Returns:
            List of contact dicts. Empty list if no cached contacts.
        """
        return self._fetchall(
            "SELECT * FROM hr_contacts WHERE company_domain = ? ORDER BY verified DESC",
            (domain,)
        )

    def mark_hr_contact_verified(self, hr_email: str) -> bool:
        """Marks an HR contact email as MX-verified (verified=1)."""
        cursor = self._execute(
            "UPDATE hr_contacts SET verified = 1 WHERE hr_email = ?",
            (hr_email,)
        )
        return cursor is not None and cursor.rowcount > 0

    # ══════════════════════════════════════════════════════════════════════
    # TABLE 3: daily_stats — CRUD Operations
    # ══════════════════════════════════════════════════════════════════════

    def save_daily_stats(self, stats: Dict[str, Any]) -> bool:
        """
        Inserts or replaces today's pipeline run statistics.

        Uses INSERT OR REPLACE — if today's row already exists
        (e.g., agent ran twice today), it overwrites with latest data.

        Args:
            stats: Dict with keys matching daily_stats columns:
                   - date, total_scraped, total_new, total_scored,
                     total_applied, total_emailed, total_dripped,
                     total_failed, run_time_seconds

        Returns:
            True if saved, False on error.
        """
        run_date = stats.get("date", date.today().isoformat())
        cursor = self._execute(
            """
            INSERT OR REPLACE INTO daily_stats
                (date, total_scraped, total_new, total_scored,
                 total_applied, total_emailed, total_dripped,
                 total_failed, run_time_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_date,
                stats.get("total_scraped", 0),
                stats.get("total_new", 0),
                stats.get("total_scored", 0),
                stats.get("total_applied", 0),
                stats.get("total_emailed", 0),
                stats.get("total_dripped", 0),
                stats.get("total_failed", 0),
                stats.get("run_time_seconds", 0.0),
            )
        )
        success = cursor is not None
        if success:
            log.info("📊 Daily stats saved for %s", run_date)
        return success

    def get_recent_stats(self, days: int = 7) -> List[Dict]:
        """
        Returns the last N days of run statistics.

        Used by the Flask dashboard to draw the 7-day trend chart.

        Args:
            days: Number of past days to retrieve. Default 7.

        Returns:
            List of daily_stats dicts ordered by date ascending.
        """
        return self._fetchall(
            """
            SELECT * FROM daily_stats
            ORDER BY date DESC
            LIMIT ?
            """,
            (days,)
        )

    def get_today_stats(self) -> Optional[Dict]:
        """Returns today's stats row, or None if the agent hasn't run today."""
        return self._fetchone(
            "SELECT * FROM daily_stats WHERE date = ?",
            (date.today().isoformat(),)
        )

    def get_total_stats(self) -> Dict[str, int]:
        """
        Returns lifetime aggregate statistics across all runs.

        Used by the dashboard Overview cards to show totals.

        Returns:
            Dict with keys: total_scraped, total_applied, total_emailed, runs
        """
        result = self._fetchone(
            """
            SELECT
                SUM(total_scraped)  AS total_scraped,
                SUM(total_applied)  AS total_applied,
                SUM(total_emailed)  AS total_emailed,
                COUNT(*)            AS total_runs
            FROM daily_stats
            """
        )
        return result or {"total_scraped": 0, "total_applied": 0, "total_emailed": 0, "total_runs": 0}

    # ══════════════════════════════════════════════════════════════════════
    # TABLE 4: drip_outreach — CRUD Operations
    # ══════════════════════════════════════════════════════════════════════

    def import_drip_contacts_from_csv(self, csv_path: Path) -> int:
        """
        Bulk-imports HR contacts from a CSV file into drip_outreach table.

        CSV format expected:
            email,name,company,designation
            hr@company.com,Jane Doe,Company X,HR Manager

        Args:
            csv_path: Path to the hr_contacts.csv file.

        Returns:
            Number of new contacts imported.
        """
        import csv

        if not csv_path.exists():
            log.warning("⚠️  Drip contacts CSV not found: %s", csv_path)
            return 0

        imported = 0
        with open(csv_path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                email = row.get("email", "").strip()
                if not email:
                    continue
                cursor = self._execute(
                    """
                    INSERT OR IGNORE INTO drip_outreach
                        (email, name, company, designation, status)
                    VALUES (?, ?, ?, ?, 'pending')
                    """,
                    (
                        email,
                        row.get("name", "").strip(),
                        row.get("company", "").strip(),
                        row.get("designation", "").strip(),
                    )
                )
                if cursor and cursor.rowcount > 0:
                    imported += 1

        log.info("📥 Imported %d new drip contacts from %s", imported, csv_path.name)
        return imported

    def get_pending_drip_contacts(self, limit: int = 10) -> List[Dict]:
        """
        Returns the next batch of un-contacted HR prospects.

        Called daily by hr_drip_node.py to get the next 10 contacts
        in the drip sequence.

        Args:
            limit: Max contacts to return per run (default 10).

        Returns:
            List of drip_outreach dicts with status='pending'.
        """
        return self._fetchall(
            """
            SELECT * FROM drip_outreach
            WHERE status = 'pending'
            ORDER BY id ASC
            LIMIT ?
            """,
            (limit,)
        )

    def mark_drip_sent(self, email: str) -> bool:
        """Marks a drip contact as contacted with today's date."""
        cursor = self._execute(
            """
            UPDATE drip_outreach
            SET status = 'sent', sent_date = ?
            WHERE email = ?
            """,
            (date.today().isoformat(), email)
        )
        return cursor is not None and cursor.rowcount > 0

    def mark_drip_replied(self, email: str) -> bool:
        """Marks a drip contact as having replied (detected via IMAP)."""
        cursor = self._execute(
            "UPDATE drip_outreach SET status = 'replied' WHERE email = ?",
            (email,)
        )
        return cursor is not None and cursor.rowcount > 0

    # ══════════════════════════════════════════════════════════════════════
    # Utility / Health Methods
    # ══════════════════════════════════════════════════════════════════════

    def get_database_health(self) -> Dict[str, Any]:
        """
        Returns a health check summary of the database.

        Used by the Flask dashboard /api/health endpoint.

        Returns:
            Dict with table row counts and database file size.
        """
        counts = {}
        for table in ("applications", "hr_contacts", "daily_stats", "drip_outreach"):
            result = self._fetchone(f"SELECT COUNT(*) AS cnt FROM {table}")
            counts[table] = result["cnt"] if result else 0

        db_size_kb = round(self.db_path.stat().st_size / 1024, 1) if self.db_path.exists() else 0

        return {
            "status": "healthy",
            "db_path": str(self.db_path),
            "db_size_kb": db_size_kb,
            "row_counts": counts,
            "checked_at": datetime.now().isoformat(),
        }

    def clear_test_data(self) -> None:
        """
        Deletes all rows from all tables. Used ONLY in test environments.

        DANGER: Never call this in production. It wipes all history!
        Protected by a check on the database filename.
        """
        if "test" not in str(self.db_path).lower():
            log.error("⛔ clear_test_data() refused — database is not a test DB!")
            return

        for table in ("applications", "hr_contacts", "daily_stats", "drip_outreach"):
            self._execute(f"DELETE FROM {table}")
        log.warning("🧹 All test data cleared from: %s", self.db_path)
