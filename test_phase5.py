"""
test_phase5.py — Phase 5 Multi-Portal Job Scrapers Verification Test
====================================================================
Tests:
  1. BaseScraper contract & SHA-256 hash generation
  2. RemoteOKScraper (Public REST API via requests)
  3. InternshalaScraper (Static HTML via BeautifulSoup4)
  4. LinkedInScraper (Headless browser via Playwright)
  5. scrape_all_portals() aggregator & error-resilience

Usage:
    python test_phase5.py
"""

import sys
from scrapers import (
    BaseScraper,
    RemoteOKScraper,
    InternshalaScraper,
    LinkedInScraper,
    scrape_all_portals,
)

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
print(f"{BOLD}  Phase 5 Multi-Portal Job Scrapers Verification Test{RESET}")
print(f"{BOLD}{'='*60}{RESET}\n")

# ── 1. BaseScraper Contract Test ───────────────────────────────────────────
print(f"{BOLD}[1] BaseScraper Contract & SHA-256 Hashing{RESET}")
url_test = "https://example.com/jobs/view/12345?ref=tracker"
hash_val = BaseScraper.generate_job_hash(url_test)
check("generate_job_hash() returns 16-char string", len(hash_val) == 16)
check("generate_job_hash() is deterministic", BaseScraper.generate_job_hash(url_test) == hash_val)

# ── 2. RemoteOK Scraper Test (Public JSON API) ─────────────────────────────
print(f"\n{BOLD}[2] RemoteOK Scraper (Public JSON API){RESET}")
remoteok = RemoteOKScraper()
remote_jobs = remoteok.scrape(keywords=["python", "machine learning", "ai", "engineer"], limit=3)
check("RemoteOK returned at least 1 job", len(remote_jobs) > 0)
if remote_jobs:
    first = remote_jobs[0]
    check("RemoteOK job has 'job_title'", bool(first.get("job_title")))
    check("RemoteOK job has 'company'", bool(first.get("company")))
    check("RemoteOK job has 'job_hash' (16 chars)", len(first.get("job_hash", "")) == 16)
    check("RemoteOK job portal is 'remoteok'", first.get("portal") == "remoteok")
    print(f"     Sample: [{first.get('company')}] {first.get('job_title')} ({first.get('location')})")

# ── 3. Internshala Scraper Test (Static HTML / BS4) ────────────────────────
print(f"\n{BOLD}[3] Internshala Scraper (BeautifulSoup4){RESET}")
internshala = InternshalaScraper()
intern_jobs = internshala.scrape(keywords=["machine learning", "python"], limit=3)
check("Internshala returned at least 1 job", len(intern_jobs) > 0)
if intern_jobs:
    first = intern_jobs[0]
    check("Internshala job has 'job_title'", bool(first.get("job_title")))
    check("Internshala job has 'company'", bool(first.get("company")))
    check("Internshala job portal is 'internshala'", first.get("portal") == "internshala")
    print(f"     Sample: [{first.get('company')}] {first.get('job_title')} ({first.get('location')})")

# ── 4. LinkedIn Scraper Test (Playwright Headless Browser) ─────────────────
print(f"\n{BOLD}[4] LinkedIn Scraper (Playwright Headless Chromium){RESET}")
linkedin = LinkedInScraper()
linkedin_jobs = linkedin.scrape(keywords=["Machine Learning Engineer"], limit=2)
check("LinkedIn returned at least 1 job", len(linkedin_jobs) > 0)
if linkedin_jobs:
    first = linkedin_jobs[0]
    check("LinkedIn job has 'job_title'", bool(first.get("job_title")))
    check("LinkedIn job portal is 'linkedin'", first.get("portal") == "linkedin")
    print(f"     Sample: [{first.get('company')}] {first.get('job_title')} ({first.get('location')})")

# ── 5. Unified Aggregator Test ─────────────────────────────────────────────
print(f"\n{BOLD}[5] Unified Aggregator (scrape_all_portals){RESET}")
all_jobs = scrape_all_portals(keywords=["machine learning", "python", "ai"], limit_per_portal=2)
check(f"scrape_all_portals() collected aggregated listings ({len(all_jobs)} jobs)", len(all_jobs) >= 3)

portals_found = {j.get("portal") for j in all_jobs}
check("All 3 portals represented in results", len(portals_found) >= 3)
print(f"     Portals aggregated: {portals_found}")

# ── Summary ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}{'='*60}{RESET}")
total = passed + failed
print(f"  Results: {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET} out of {total} checks")

if failed == 0:
    print(f"\n  {GREEN}{BOLD}✅ Phase 5 COMPLETE — Multi-Portal Job Scrapers verified!{RESET}")
    print(f"  {GREEN}Ready for Phase 6: Filtering and Deduplication Engine.{RESET}")
else:
    print(f"\n  {RED}{BOLD}❌ Phase 5 incomplete — please check the failures above.{RESET}")

print(f"{BOLD}{'='*60}{RESET}\n")

sys.exit(0 if failed == 0 else 1)
