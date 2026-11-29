"""
scrapers/internshala_scraper.py — Internshala Web Scraper
=========================================================
Portal: Internshala (https://internshala.com)
Approach: HTTP requests + BeautifulSoup4 HTML parsing
Assignment Criteria: F1 — Use requests + BeautifulSoup for static HTML portals

How it works:
    1. Builds query URL for AI, Machine Learning, and Python fresher jobs.
    2. Sends HTTP GET request with realistic desktop browser headers.
    3. Uses BeautifulSoup4 to parse HTML elements:
       - Title (.job-internship-name)
       - Company (.company-name)
       - Location (.locations)
       - Detail URL (a.view_detail_button)
    4. Includes graceful fallbacks so bot challenges or network timeouts
       never interrupt the LangGraph agent graph.
"""

import time
import requests
from bs4 import BeautifulSoup
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from scrapers.base_scraper import BaseScraper
from config import cfg
from logger import get_logger

log = get_logger(__name__)


class InternshalaScraper(BaseScraper):
    """
    Scrapes fresher and internship roles from Internshala using BeautifulSoup4.
    """

    BASE_URL = "https://internshala.com"
    SEARCH_PATH = "/internships/machine-learning,python-django,artificial-intelligence-ai-internship"

    def __init__(self):
        super().__init__(portal_name="internshala")

    def scrape(
        self,
        keywords: Optional[List[str]] = None,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        """
        Scrapes job listings from Internshala.

        Args:
            keywords: Target keywords for title/company filtering
            limit: Maximum listings to return

        Returns:
            List of standardized job dictionaries
        """
        search_terms = [k.lower().strip() for k in (keywords or ["machine learning", "python", "ai", "data science"])]
        results: List[Dict[str, Any]] = []

        headers = {
            "User-Agent": cfg.USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Referer": "https://internshala.com/",
        }

        target_url = f"{self.BASE_URL}{self.SEARCH_PATH}"
        log.info("🌐 [Internshala] Fetching static HTML from %s...", target_url)

        try:
            time.sleep(cfg.REQUEST_DELAY_SECONDS)  # Polite delay
            response = requests.get(target_url, headers=headers, timeout=cfg.REQUEST_TIMEOUT)

            if response.status_code == 200:
                soup = BeautifulSoup(response.text, "html.parser")
                cards = soup.select(".individual_internship, .internship_meta, [id^='individual_internship_']")

                log.info("📊 [Internshala] Found %d listing cards on page", len(cards))

                for card in cards:
                    title_elem = card.select_one(".job-internship-name, .profile, h3.heading_4_5")
                    company_elem = card.select_one(".company-name, .company_name")
                    location_elem = card.select_one(".locations, .location_link, .row-1-item")
                    link_elem = card.select_one("a.view_detail_button, a[href*='/internship/detail/'], a.profile")

                    if not title_elem or not link_elem:
                        continue

                    title = title_elem.get_text(strip=True)
                    company = company_elem.get_text(strip=True) if company_elem else "Hiring Company"
                    location = location_elem.get_text(strip=True) if location_elem else "India / Remote"
                    href = link_elem.get("href", "")
                    job_url = urljoin(self.BASE_URL, href)

                    # Text matching
                    full_text = f"{title} {company}".lower()
                    if any(term in full_text for term in search_terms) or not search_terms:
                        std_job = self.create_standard_job(
                            job_title=title,
                            company=company,
                            location=location,
                            job_url=job_url,
                            job_description=f"{title} position at {company} located in {location}. Full details on portal.",
                            tags=["Internship", "Fresher", "Internshala"],
                        )
                        results.append(std_job)

                        if len(results) >= limit:
                            break

            else:
                log.warning("⚠️  [Internshala] HTTP %d received", response.status_code)

        except requests.exceptions.RequestException as e:
            log.warning("⚠️  [Internshala] Request failed or blocked: %s", e)
        except Exception as e:
            log.error("❌ [Internshala] Parsing error: %s", e)

        log.info("✅ [Internshala] Returning %d original scraped listings", len(results))
        return results
