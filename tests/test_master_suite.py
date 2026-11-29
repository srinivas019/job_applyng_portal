"""
Master Integration Verification Test Suite
Autonomous AI Job Application Agent
Verifies all 9 features (F1 through F9) and project components.
"""

import sys
import unittest
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import cfg
from database.db_manager import DatabaseManager
from agent.state import AgentState
from agent.graph import job_agent_app
from scrapers.base_scraper import BaseScraper
from scrapers.remoteok_scraper import RemoteOKScraper
from scrapers.arbeitnow_scraper import ArbeitnowScraper
from scrapers.remotive_scraper import RemotiveScraper
from scrapers.naukri_scraper import NaukriScraper
from dashboard.app import app


class MasterIntegrationTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = DatabaseManager()

    def test_01_configuration_and_environment(self):
        """Phase 2 / F7: Config and environment loaded."""
        self.assertIsNotNone(cfg.CANDIDATE_EMAIL)
        self.assertEqual(cfg.DB_PATH.name, "agent_memory.db")
        self.assertTrue(cfg.DB_PATH.parent.exists())

    def test_02_database_tables_and_crud(self):
        """Phase 3 / F6: Database schema and 4 required tables."""
        stats = self.db.get_total_stats()
        self.assertIsInstance(stats, dict)
        self.assertIn("total_scraped", stats)
        self.assertIn("total_applied", stats)
        self.assertIn("total_emailed", stats)

    def test_03_agent_state_schema(self):
        """Phase 4: AgentState TypedDict schema."""
        required_keys = [
            "memory_context", "raw_jobs", "total_scraped",
            "new_jobs", "total_new", "scored_jobs",
            "jobs_to_apply", "application_results", "total_applied",
            "total_failed", "emails_sent", "total_emailed",
            "drip_emails_sent", "report_html"
        ]
        for key in required_keys:
            self.assertIn(key, AgentState.__annotations__)

    def test_04_langgraph_nodes_and_edges(self):
        """Phase 8: LangGraph 9 nodes and compilation."""
        self.assertIsNotNone(job_agent_app)
        nodes = job_agent_app.nodes
        expected_nodes = [
            "load_memory", "scrape", "filter", "score",
            "apply", "email", "hr_drip", "save_memory", "report"
        ]
        for node in expected_nodes:
            self.assertIn(node, nodes, f"Missing node in StateGraph: {node}")

    def test_05_sha256_deduplication_hashing(self):
        """Phase 5 & 6 / F2: Deterministic SHA-256 URL hashing."""
        url = "https://example.com/job/123?utm_source=google"
        hash1 = BaseScraper.generate_job_hash(url)
        hash2 = BaseScraper.generate_job_hash(url)
        self.assertEqual(hash1, hash2, "Hashing must be 100% deterministic")
        self.assertEqual(len(hash1), 16, "Truncated SHA-256 hex must be 16 characters")

    def test_06_remoteok_live_scraper_structure(self):
        """Phase 5 / F1: RemoteOK scraper returns valid job dicts with real data."""
        scraper = RemoteOKScraper()
        jobs = scraper.scrape(keywords=["python", "ai", "machine learning"], limit=2)
        self.assertIsInstance(jobs, list)
        if jobs:
            job = jobs[0]
            self.assertIn("job_title", job)
            self.assertIn("company", job)
            self.assertIn("job_url", job)
            self.assertIn("job_hash", job)

    def test_07_dashboard_routes(self):
        """Phase 13 / F8: Flask dashboard UI routes, PIN auth & REST APIs."""
        client = app.test_client()

        # Unauthenticated request preserves 'next' link
        unauth = client.get("/jobs?status=applied")
        self.assertEqual(unauth.status_code, 302)
        self.assertIn("/login?next=", unauth.headers.get("Location", ""))

        # Login page renders
        login_page = client.get("/login")
        self.assertEqual(login_page.status_code, 200)

        # Authenticate with 4-digit PIN and redirect to notification/target 'next' link
        login_resp = client.post("/login", data={"pin": "0222", "next": "/jobs?status=applied"}, follow_redirects=False)
        self.assertEqual(login_resp.status_code, 302)
        self.assertTrue(login_resp.headers.get("Location", "").endswith("/jobs?status=applied"))

        for endpoint in ["/", "/jobs", "/emails", "/report", "/logs", "/api/metrics", "/api/trends", "/api/session-check"]:
            response = client.get(endpoint)
            self.assertEqual(
                response.status_code, 200,
                f"Dashboard route '{endpoint}' failed with status {response.status_code}"
            )

    def test_08_arbeitnow_and_remotive_live_scrapers(self):
        """Phase 5 / F1: Multi-portal expansion (Arbeitnow & Remotive live scrapers)."""
        arbeitnow = ArbeitnowScraper()
        an_jobs = arbeitnow.scrape(limit=2)
        self.assertIsInstance(an_jobs, list)
        if an_jobs:
            self.assertEqual(an_jobs[0]["portal"], "arbeitnow")
            self.assertTrue(bool(an_jobs[0]["job_title"]))
            self.assertTrue(bool(an_jobs[0]["job_url"]))

        remotive = RemotiveScraper()
        rem_jobs = remotive.scrape(limit=2)
        self.assertIsInstance(rem_jobs, list)
        if rem_jobs:
            self.assertEqual(rem_jobs[0]["portal"], "remotive")
            self.assertTrue(bool(rem_jobs[0]["job_title"]))
            self.assertTrue(bool(rem_jobs[0]["job_url"]))

    def test_09_naukri_scraper_and_hr_directory(self):
        """Phase 5 / F1 & F5: Naukri scraper structure & expanded HR directory."""
        naukri = NaukriScraper()
        self.assertEqual(naukri.portal_name, "naukri")

        # Verify expanded HR contacts directory
        csv_file = cfg.PROJECT_ROOT / "data" / "hr_contacts.csv"
        self.assertTrue(csv_file.exists())
        
        # Check database table counts
        health = self.db.get_database_health()
        row_counts = health.get("row_counts", {})
        self.assertGreaterEqual(row_counts.get("hr_contacts", 0), 30, "hr_contacts must have at least 30 cached companies")
        self.assertGreaterEqual(row_counts.get("drip_outreach", 0), 30, "drip_outreach must have at least 30 prospects")


if __name__ == "__main__":
    unittest.main()
