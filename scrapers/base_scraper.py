"""
scrapers/base_scraper.py — Abstract Base Class for Job Scrapers
===============================================================
Purpose:
    In object-oriented programming, an Abstract Base Class (ABC) defines
    a common blueprint (contract) that all scraper subclasses must follow.

Why this is needed:
    Each job portal (RemoteOK, Internshala, LinkedIn) has a completely
    different format — some return JSON APIs, some return static HTML,
    others require headless browser automation.
    By enforcing BaseScraper, every scraper is guaranteed to return a
    standardized List[Dict[str, Any]] with the exact same keys:
    - job_title
    - company
    - location
    - job_url
    - portal
    - job_description

Architecture:
    BaseScraper (ABC)
       ├── RemoteOKScraper (Public REST API via requests)
       ├── InternshalaScraper (Static HTML via requests + BeautifulSoup)
       └── LinkedInScraper (Dynamic JS-rendered pages via Playwright)
"""

import hashlib
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from logger import get_logger

log = get_logger(__name__)


class BaseScraper(ABC):
    """
    Abstract base class that all portal scrapers inherit from.
    """

    def __init__(self, portal_name: str):
        """
        Args:
            portal_name (str): Identifier for the portal (e.g. 'remoteok', 'internshala', 'linkedin')
        """
        self.portal_name = portal_name.lower().strip()

    @abstractmethod
    def scrape(self, keywords: Optional[List[str]] = None, limit: int = 15) -> List[Dict[str, Any]]:
        """
        Scrape job listings matching the given keywords.

        Args:
            keywords: List of target role keywords (e.g. ['python', 'machine learning'])
            limit: Maximum number of listings to return.

        Returns:
            List of standardized job dictionaries.
        """
        pass

    @staticmethod
    def generate_job_hash(job_url: str) -> str:
        """
        Generates a 16-character SHA-256 hash from a normalized job URL.
        This provides the unique deduplication key for the SQLite applications table.

        Args:
            job_url: Full URL string.

        Returns:
            First 16 characters of the hexadecimal SHA-256 digest.
        """
        # Clean URL: strip whitespace and lowercase scheme/host
        clean_url = (job_url or "").strip().lower()
        digest = hashlib.sha256(clean_url.encode("utf-8")).hexdigest()
        return digest[:16]

    def create_standard_job(
        self,
        job_title: str,
        company: str,
        location: str,
        job_url: str,
        job_description: str = "",
        salary: str = "",
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Formats a raw listing into the strict dictionary schema required by
        AgentState and db_manager.py.
        """
        job_url_clean = (job_url or "").strip()
        return {
            "job_hash": self.generate_job_hash(job_url_clean),
            "job_title": (job_title or "").strip(),
            "company": (company or "").strip(),
            "location": (location or "Remote").strip(),
            "portal": self.portal_name,
            "job_url": job_url_clean,
            "job_description": (job_description or "").strip(),
            "salary": (salary or "").strip(),
            "tags": tags or [],
        }
