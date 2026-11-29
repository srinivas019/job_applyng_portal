"""
scrapers package initialization
Exposes all individual portal scrapers and a unified aggregator.
"""

from typing import Any, Dict, List, Optional
from scrapers.base_scraper import BaseScraper
from scrapers.remoteok_scraper import RemoteOKScraper
from scrapers.internshala_scraper import InternshalaScraper
from scrapers.linkedin_scraper import LinkedInScraper
from scrapers.arbeitnow_scraper import ArbeitnowScraper
from scrapers.remotive_scraper import RemotiveScraper
from scrapers.naukri_scraper import NaukriScraper
from logger import get_logger

log = get_logger(__name__)


def scrape_all_portals(
    keywords: Optional[List[str]] = None,
    limit_per_portal: int = 5,
) -> List[Dict[str, Any]]:
    """
    Executes all configured scrapers in sequence.
    Guarantees that one scraper's failure never crashes the overall pipeline.

    Args:
        keywords: List of target job keywords
        limit_per_portal: Maximum listings to fetch per portal

    Returns:
        Combined list of standardized job dictionaries
    """
    scrapers = [
        RemoteOKScraper(),
        InternshalaScraper(),
        LinkedInScraper(),
        ArbeitnowScraper(),
        RemotiveScraper(),
        NaukriScraper(),
    ]

    all_jobs: List[Dict[str, Any]] = []

    for scraper in scrapers:
        try:
            log.info("🚀 Running scraper: %s", scraper.portal_name)
            jobs = scraper.scrape(keywords=keywords, limit=limit_per_portal)
            log.info("📥 %s returned %d jobs", scraper.portal_name, len(jobs))
            all_jobs.extend(jobs)
        except Exception as e:
            log.error("❌ Scraper %s failed unexpectedly: %s", scraper.portal_name, e)

    log.info("🏁 Aggregated total: %d jobs across %d scrapers", len(all_jobs), len(scrapers))
    return all_jobs


__all__ = [
    "BaseScraper",
    "RemoteOKScraper",
    "InternshalaScraper",
    "LinkedInScraper",
    "ArbeitnowScraper",
    "RemotiveScraper",
    "NaukriScraper",
    "scrape_all_portals",
]
