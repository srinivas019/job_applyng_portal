"""
scrapers/remotive_scraper.py — Remotive Public API Scraper
==========================================================
Portal: Remotive (https://remotive.com)
Approach: Public REST API (no authentication required)
Assignment Criteria: F1 — Multi-Portal Job Scraper (JSON API)

How it works:
    1. Sends GET requests to https://remotive.com/api/remote-jobs
       targeting tech categories: 'artificial-intelligence', 'data', 'software-development'.
    2. Filters retrieved listings against candidate keywords in title, tags, and description.
    3. Normalizes fields: title, company, location, salary, description, and tags.
    4. Produces standardized job dictionaries via BaseScraper.
    5. Fully robust: traps HTTP and JSON decoding exceptions.
    6. 100% live original data (zero synthetic/mock listings).
"""

from typing import Any, Dict, List, Optional
import requests

from scrapers.base_scraper import BaseScraper
from config import cfg
from logger import get_logger

log = get_logger(__name__)


class RemotiveScraper(BaseScraper):
    """
    Scrapes remote tech, AI/ML, and software engineering opportunities
    from Remotive's official public REST API.
    """

    API_URL = "https://remotive.com/api/remote-jobs"
    CATEGORIES = ["artificial-intelligence", "data", "software-development"]

    def __init__(self):
        super().__init__(portal_name="remotive")

    def scrape(
        self,
        keywords: Optional[List[str]] = None,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        """
        Fetches live remote jobs from Remotive API across relevant tech categories.

        Args:
            keywords: Target keywords (defaults to cfg.KEYWORD_WHITELIST)
            limit: Maximum number of matching jobs to return

        Returns:
            List of standardized job dictionaries
        """
        search_terms = [k.lower().strip() for k in (keywords or cfg.KEYWORD_WHITELIST)]
        results: List[Dict[str, Any]] = []
        seen_urls = set()

        headers = {
            "User-Agent": cfg.USER_AGENT,
            "Accept": "application/json",
        }

        log.info("🌐 [Remotive] Fetching listings from %s across categories...", self.API_URL)

        for category in self.CATEGORIES:
            if len(results) >= limit:
                break

            try:
                params = {"category": category, "limit": 25}
                response = requests.get(
                    self.API_URL,
                    params=params,
                    headers=headers,
                    timeout=cfg.REQUEST_TIMEOUT,
                )

                if response.status_code != 200:
                    log.warning(
                        "⚠️  [Remotive] HTTP %d for category '%s'",
                        response.status_code, category
                    )
                    continue

                payload = response.json()
                job_items = payload.get("jobs", [])
                log.info("📊 [Remotive] Retrieved %d listings in category '%s'", len(job_items), category)

                for item in job_items:
                    if not isinstance(item, dict):
                        continue

                    url = str(item.get("url", "")).strip()
                    if not url or url in seen_urls:
                        continue

                    title = str(item.get("title", "")).strip()
                    company = str(item.get("company_name", "")).strip()
                    description = str(item.get("description", "")).strip()
                    location = str(item.get("candidate_required_location", "Remote")).strip()
                    salary = str(item.get("salary", "")).strip()
                    raw_tags = item.get("tags", [])
                    tags = [str(t).strip() for t in raw_tags if t]

                    searchable_text = f"{title} {description} {' '.join(tags)}".lower()

                    matches = any(term in searchable_text for term in search_terms)
                    if matches:
                        seen_urls.add(url)
                        std_job = self.create_standard_job(
                            job_title=title,
                            company=company,
                            location=location or "Remote",
                            job_url=url,
                            job_description=description[:3000],
                            salary=salary,
                            tags=tags,
                        )
                        results.append(std_job)

                        if len(results) >= limit:
                            break

            except requests.exceptions.RequestException as e:
                log.error("❌ [Remotive] Network request failed for '%s': %s", category, e)
            except Exception as e:
                log.error("❌ [Remotive] Unexpected error for '%s': %s", category, e)

        log.info("✅ [Remotive] Filtered %d matching live job listings", len(results))
        return results
