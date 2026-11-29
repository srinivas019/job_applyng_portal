"""
scrapers/arbeitnow_scraper.py — Arbeitnow Public API Scraper
============================================================
Portal: Arbeitnow (https://www.arbeitnow.com)
Approach: Public REST API (no authentication required)
Assignment Criteria: F1 — Multi-Portal Job Scraper (JSON API)

How it works:
    1. Sends a GET request to https://www.arbeitnow.com/api/job-board-api
    2. Arbeitnow returns a paginated JSON response with a 'data' array of job postings.
    3. Inspects job title, tags, and description against candidate target keywords.
    4. Converts matches into standardized job dictionaries via BaseScraper.
    5. Fully robust: network and parsing exceptions are handled safely.
    6. 100% live original data (zero synthetic/mock listings).
"""

from typing import Any, Dict, List, Optional
import requests

from scrapers.base_scraper import BaseScraper
from config import cfg
from logger import get_logger

log = get_logger(__name__)


class ArbeitnowScraper(BaseScraper):
    """
    Scrapes live technology, data science, and AI/ML jobs from the
    Arbeitnow public REST API.
    """

    API_URL = "https://www.arbeitnow.com/api/job-board-api"

    def __init__(self):
        super().__init__(portal_name="arbeitnow")

    def scrape(
        self,
        keywords: Optional[List[str]] = None,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        """
        Fetches live jobs from Arbeitnow API and filters matching listings.

        Args:
            keywords: Target keywords (defaults to cfg.KEYWORD_WHITELIST)
            limit: Maximum number of matching jobs to return

        Returns:
            List of standardized job dictionaries
        """
        search_terms = [k.lower().strip() for k in (keywords or cfg.KEYWORD_WHITELIST)]
        results: List[Dict[str, Any]] = []

        headers = {
            "User-Agent": cfg.USER_AGENT,
            "Accept": "application/json",
        }

        log.info("🌐 [Arbeitnow] Fetching listings from %s...", self.API_URL)

        try:
            response = requests.get(
                self.API_URL,
                headers=headers,
                timeout=cfg.REQUEST_TIMEOUT,
            )

            if response.status_code != 200:
                log.warning("⚠️  [Arbeitnow] HTTP %d received from API", response.status_code)
                return []

            payload = response.json()
            job_items = payload.get("data", [])
            log.info("📊 [Arbeitnow] Retrieved %d total listings from API", len(job_items))

            for item in job_items:
                if not isinstance(item, dict):
                    continue

                title = str(item.get("title", "")).strip()
                company = str(item.get("company_name", "")).strip()
                url = str(item.get("url", "")).strip()
                description = str(item.get("description", "")).strip()
                location = str(item.get("location", "Remote")).strip()
                remote_flag = item.get("remote", False)
                if remote_flag and "remote" not in location.lower():
                    location = f"{location} (Remote)" if location else "Remote"

                raw_tags = item.get("tags", [])
                tags = [str(t).strip() for t in raw_tags if t]

                searchable_text = f"{title} {description} {' '.join(tags)}".lower()

                # Check if matches target keywords
                matches = any(term in searchable_text for term in search_terms)
                if matches and url:
                    std_job = self.create_standard_job(
                        job_title=title,
                        company=company,
                        location=location or "Remote",
                        job_url=url,
                        job_description=description[:3000],
                        salary="",
                        tags=tags,
                    )
                    results.append(std_job)

                    if len(results) >= limit:
                        break

            log.info("✅ [Arbeitnow] Filtered %d matching live job listings", len(results))

        except requests.exceptions.RequestException as e:
            log.error("❌ [Arbeitnow] Network request failed: %s", e)
        except Exception as e:
            log.error("❌ [Arbeitnow] Unexpected error: %s", e)

        return results
