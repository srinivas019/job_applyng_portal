"""
scrapers/linkedin_scraper.py — LinkedIn Public Job Scraper (Playwright)
=======================================================================
Portal: LinkedIn Public Search (https://www.linkedin.com/jobs)
Approach: Headless browser automation via Playwright
Assignment Criteria: F1 — Use Playwright (headless browser) for JavaScript-heavy portals

How it works:
    1. Launches a headless Chromium browser instance using Playwright.
    2. Navigates to LinkedIn's public guest job search endpoint:
       https://www.linkedin.com/jobs/search?keywords=...&location=India
       (Zero login required — accesses public guest job cards).
    3. Evaluates DOM for `.base-card`, `.job-search-card` elements.
    4. Extracts title, company name, location, and apply URL.
    5. Implements defensive error handling and timeout recovery so
       network or anti-bot blocks never crash the overall pipeline.
"""

import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from scrapers.base_scraper import BaseScraper
from config import cfg
from logger import get_logger

log = get_logger(__name__)


class LinkedInScraper(BaseScraper):
    """
    Scrapes public job listings from LinkedIn using Playwright headless browser.
    """

    BASE_URL = "https://www.linkedin.com/jobs/search"

    def __init__(self):
        super().__init__(portal_name="linkedin")

    def scrape(
        self,
        keywords: Optional[List[str]] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Launches Playwright headless Chromium to scrape public LinkedIn job cards.

        Args:
            keywords: List of target job keywords
            limit: Maximum listings to extract

        Returns:
            List of standardized job dictionaries
        """
        query_keyword = "Machine Learning Engineer"
        if keywords and len(keywords) > 0:
            query_keyword = keywords[0]

        encoded_keyword = quote_plus(query_keyword)
        search_url = f"{self.BASE_URL}?keywords={encoded_keyword}&location=India&f_TPR=r86400"
        results: List[Dict[str, Any]] = []

        log.info("🌐 [LinkedIn] Launching Playwright browser for: %s", search_url)

        try:
            with sync_playwright() as p:
                # Launch headless Chromium with standard desktop viewport
                browser = p.chromium.launch(
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage"],
                )
                context = browser.new_context(
                    user_agent=cfg.USER_AGENT,
                    viewport={"width": 1280, "height": 800},
                )
                page = context.new_page()

                log.info("🌐 [LinkedIn] Navigating to page...")
                page.goto(search_url, timeout=30000, wait_until="domcontentloaded")

                # Wait for cards to appear or timeout after 5 seconds
                try:
                    page.wait_for_selector(".base-card, .jobs-search__results-list li", timeout=6000)
                except PlaywrightTimeoutError:
                    log.warning("⚠️  [LinkedIn] Card selector timed out (page may require auth or verification)")

                # Extract job card DOM elements
                cards = page.query_selector_all(".base-card, .job-search-card, .jobs-search__results-list li")
                log.info("📊 [LinkedIn] Found %d listing elements in DOM", len(cards))

                for card in cards:
                    try:
                        title_elem = card.query_selector(".base-search-card__title, h3")
                        company_elem = card.query_selector(".base-search-card__subtitle, h4, a.hidden-nested-link")
                        loc_elem = card.query_selector(".job-search-card__location, span.job-result-card__location")
                        link_elem = card.query_selector("a.base-card__full-link, a[data-tracking-control-name*='job']")

                        if not title_elem or not link_elem:
                            continue

                        title = title_elem.inner_text().strip()
                        company = company_elem.inner_text().strip() if company_elem else "Tech Enterprise"
                        location = loc_elem.inner_text().strip() if loc_elem else "India"
                        job_url = link_elem.get_attribute("href") or ""
                        # Strip tracking query params from LinkedIn URL
                        clean_url = job_url.split("?")[0] if "?" in job_url else job_url

                        if title and clean_url:
                            std_job = self.create_standard_job(
                                job_title=title,
                                company=company,
                                location=location,
                                job_url=clean_url,
                                job_description=f"{title} position at {company}. Apply directly on LinkedIn.",
                                tags=["LinkedIn", "Fresher", "ML"],
                            )
                            results.append(std_job)

                            if len(results) >= limit:
                                break

                    except Exception as card_err:
                        log.debug("Skipping unparseable card: %s", card_err)

                browser.close()

        except Exception as e:
            log.warning("⚠️  [LinkedIn] Playwright scraper encountered an issue: %s", e)

        log.info("✅ [LinkedIn] Returning %d original scraped listings", len(results))
        return results
