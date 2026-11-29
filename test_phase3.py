"""
test_phase3.py — Phase 3 Database & db_manager.py Verification Test
===================================================================
Tests all 4 SQLite tables, CRUD helpers, UNIQUE constraints,
batch insertions, and status transitions on an isolated test database.

Usage:
    python test_phase3.py
"""

import sys
import shutil
from pathlib import Path
from datetime import date

# ── Terminal colours ────────────────────────────────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
RESET  = "\033[0m"
BOLD   = "\033[1m"

passed = 0
failed = 0

def check(description: str, condition: bool, hint: str = ""):
    global passed, failed
    if condition:
        print(f"  {GREEN}✅ {description}{RESET}")
        passed += 1
    else:
        print(f"  {RED}❌ {description}{RESET}")
        if hint:
            print(f"     {YELLOW}→ Hint: {hint}{RESET}")
        failed += 1

print(f"\n{BOLD}{'='*60}{RESET}")
print(f"{BOLD}  Phase 3 Database Verification Test (db_manager.py){RESET}")
print(f"{BOLD}{'='*60}{RESET}\n")

# Use a temporary test database to keep production data clean
TEST_DB_PATH = Path("data/test_memory.db")
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

try:
    from database.db_manager import DatabaseManager
    db = DatabaseManager(db_path=TEST_DB_PATH)
    check("DatabaseManager initialized with test database", True)
    check("test_memory.db file created on disk", TEST_DB_PATH.exists())
except Exception as e:
    check(f"DatabaseManager initialization failed: {e}", False)
    sys.exit(1)

# ── TEST SUITE 1: applications Table ───────────────────────────────────────
print(f"\n{BOLD}[1] applications Table Tests{RESET}")

job_1 = {
    "job_hash": "hash_ml_001",
    "job_url": "https://remoteok.com/job/ml-fresher-001",
    "job_title": "Junior ML Developer",
    "company": "AI Frontiers",
    "location": "Remote",
    "portal": "remoteok",
    "job_description": "Looking for entry-level Python and Scikit-learn developer.",
    "relevance_score": 8.5,
    "notes": "Good match for NLP / CV skillset"
}

# 1. Insert new job
inserted = db.save_job(job_1)
check("save_job() inserted new job", inserted is True)

# 2. Check existence
exists = db.job_exists("hash_ml_001")
check("job_exists() returns True for existing hash", exists is True)

not_exists = db.job_exists("non_existent_hash")
check("job_exists() returns False for unseen hash", not_exists is False)

# 3. Duplicate rejection (UNIQUE constraint)
duplicate_attempt = db.save_job(job_1)
check("save_job() rejected duplicate hash (Integrity Protection)", duplicate_attempt is False)

# 4. Status update
updated = db.update_job_status(
    job_hash="hash_ml_001",
    status="applied",
    notes="Applied via Playwright portal form",
    applied_date="2026-11-15"
)
check("update_job_status() updated status to 'applied'", updated is True)

applied_jobs = db.get_jobs_by_status("applied")
check(
    "get_jobs_by_status('applied') returned the updated job",
    len(applied_jobs) == 1 and applied_jobs[0]["company"] == "AI Frontiers"
)

# 5. Batch insertion
batch_jobs = [
    {
        "job_hash": f"batch_hash_{i}",
        "job_url": f"https://internshala.com/job/{i}",
        "job_title": f"AI Intern {i}",
        "company": f"TechCorp {i}",
        "portal": "internshala",
        "relevance_score": 7.0 + (i * 0.2)
    }
    for i in range(5)
]
count = db.save_jobs_batch(batch_jobs)
check(f"save_jobs_batch() inserted 5 jobs at once (count={count})", count == 5)

all_hashes = db.get_all_job_hashes()
check(
    "get_all_job_hashes() loaded complete set of 6 hashes into memory",
    len(all_hashes) == 6 and "hash_ml_001" in all_hashes
)

# ── TEST SUITE 2: hr_contacts Table ─────────────────────────────────────────
print(f"\n{BOLD}[2] hr_contacts Table Tests{RESET}")

contact_1 = {
    "company": "Swiggy",
    "company_domain": "swiggy.com",
    "hr_name": "Priya Sharma",
    "hr_email": "priya.sharma@swiggy.com",
    "source": "pattern",
    "verified": 0
}

c_saved = db.save_hr_contact(contact_1)
check("save_hr_contact() inserted new contact", c_saved is True)

# Duplicate check (composite UNIQUE: company_domain + hr_email)
c_dup = db.save_hr_contact(contact_1)
check("save_hr_contact() rejected duplicate (domain + email) constraint", c_dup is False)

# Query by domain
domain_contacts = db.get_hr_contacts_by_domain("swiggy.com")
check("get_hr_contacts_by_domain() returned cached contact", len(domain_contacts) == 1)

# Verification update
v_updated = db.mark_hr_contact_verified("priya.sharma@swiggy.com")
check("mark_hr_contact_verified() set verified=1", v_updated is True)

verified_contact = db.get_hr_contacts_by_domain("swiggy.com")[0]
check("Cached contact verified flag is 1", verified_contact["verified"] == 1)

# ── TEST SUITE 3: daily_stats Table ─────────────────────────────────────────
print(f"\n{BOLD}[3] daily_stats Table Tests{RESET}")

today_str = date.today().isoformat()
daily_run_stats = {
    "date": today_str,
    "total_scraped": 25,
    "total_new": 10,
    "total_scored": 6,
    "total_applied": 3,
    "total_emailed": 2,
    "total_dripped": 5,
    "total_failed": 0,
    "run_time_seconds": 45.2
}

stats_saved = db.save_daily_stats(daily_run_stats)
check("save_daily_stats() saved today's run metrics", stats_saved is True)

today_record = db.get_today_stats()
check(
    "get_today_stats() retrieved correct metrics",
    today_record is not None and today_record["total_scraped"] == 25 and today_record["total_applied"] == 3
)

recent_history = db.get_recent_stats(days=7)
check("get_recent_stats(7) returned 7-day trend records", len(recent_history) == 1)

lifetime_totals = db.get_total_stats()
check(
    "get_total_stats() computed aggregate lifetime totals",
    lifetime_totals["total_scraped"] == 25 and lifetime_totals["total_applied"] == 3
)

# ── TEST SUITE 4: drip_outreach Table ───────────────────────────────────────
print(f"\n{BOLD}[4] drip_outreach Table Tests{RESET}")

# Create a sample test CSV for drip import
test_csv_path = Path("data/test_hr_contacts.csv")
test_csv_path.write_text(
    "email,name,company,designation\n"
    "hr1@techcorp.in,Rohan Varma,TechCorp,Lead HR\n"
    "hr2@innovate.ai,Ananya Sen,Innovate AI,Talent Acquisition\n"
    "hr3@cloudscale.io,Vikram Rao,CloudScale,Technical Recruiter\n",
    encoding="utf-8"
)

imported_drip = db.import_drip_contacts_from_csv(test_csv_path)
check(f"import_drip_contacts_from_csv() imported 3 prospects (count={imported_drip})", imported_drip == 3)

# Test pending queue
pending_drip = db.get_pending_drip_contacts(limit=2)
check("get_pending_drip_contacts(limit=2) returns batch of 2", len(pending_drip) == 2)
check("First drip contact has status='pending'", pending_drip[0]["status"] == "pending")

# Mark sent
sent_email = pending_drip[0]["email"]
mark_sent = db.mark_drip_sent(sent_email)
check(f"mark_drip_sent() updated status to 'sent' for {sent_email}", mark_sent is True)

# Mark reply
mark_reply = db.mark_drip_replied(sent_email)
check("mark_drip_replied() updated status to 'replied'", mark_reply is True)

# ── TEST SUITE 5: Health Check & Summary ───────────────────────────────────
print(f"\n{BOLD}[5] Database Health Check{RESET}")

health = db.get_database_health()
check("get_database_health() returns status 'healthy'", health.get("status") == "healthy")
check("Health row_counts has applications count > 0", health["row_counts"]["applications"] == 6)
check("Health row_counts has hr_contacts count > 0", health["row_counts"]["hr_contacts"] == 1)
check("Health row_counts has daily_stats count > 0", health["row_counts"]["daily_stats"] == 1)
check("Health row_counts has drip_outreach count > 0", health["row_counts"]["drip_outreach"] == 3)

# Cleanup test fixtures safely
del db
import gc
gc.collect()

try:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    if test_csv_path.exists():
        test_csv_path.unlink()
    for p in Path("data").glob("test_memory.db*"):
        p.unlink(missing_ok=True)
except Exception:
    pass

# ── Summary ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}{'='*60}{RESET}")
total = passed + failed
print(f"  Results: {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET} out of {total} checks")

if failed == 0:
    print(f"\n  {GREEN}{BOLD}✅ Phase 3 COMPLETE — All 4 Tables & CRUD operations verified!{RESET}")
    print(f"  {GREEN}Database layer is production-ready.{RESET}")
else:
    print(f"\n  {RED}{BOLD}❌ Phase 3 incomplete — please check the failures above.{RESET}")

print(f"{BOLD}{'='*60}{RESET}\n")

sys.exit(0 if failed == 0 else 1)
