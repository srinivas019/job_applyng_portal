"""
scrapers/remoteok_scraper.py — RemoteOK Public API Scraper
==========================================================
Portal: RemoteOK (https://remoteok.com)
Approach: Public REST API (no authentication required)
Assignment Criteria: F1 — Consume a public JSON API where available

How it works:
    1. Sends a GET request to https://remoteok.com/api
    2. RemoteOK returns a JSON array where element 0 is a legal disclaimer
       and subsequent elements are job listing objects.
    3. We inspect title, tags, and description for our target keywords.
    4. Converts matches into standardized job dictionaries.
    5. Traps all network/HTTP exceptions so scraper failures never crash the pipeline.
    6. Implements exponential-backoff retry (3 attempts) so transient DNS/TCP
       errors (e.g. momentary network hiccup) are recovered automatically.
    7. Gracefully degrades to [] on persistent failure — pipeline continues.
"""

import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import Any, Dict, List, Optional
from scrapers.base_scraper import BaseScraper
from config import cfg
from logger import get_logger

log = get_logger(__name__)

# Max retries across all RemoteOK attempts
_MAX_ATTEMPTS = 3
_BACKOFF_DELAYS = [2, 5]   # seconds between attempt 1→2 and 2→3


def _build_session() -> requests.Session:
    """
    Creates a requests.Session with an automatic urllib3 retry adapter.
    Retries on connection errors and 5xx responses (but NOT 429 — we handle
    that explicitly to avoid hammering the server on rate-limit).
    """
    session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=1.5,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class RemoteOKScraper(BaseScraper):
    """
    Scrapes remote technology jobs from the RemoteOK public JSON API.
    Resilient to transient DNS failures and 5xx errors via retry logic.
    """

    API_URL = "https://remoteok.com/api"

    def __init__(self):
        super().__init__(portal_name="remoteok")

    def scrape(
        self,
        keywords: Optional[List[str]] = None,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        """
        Fetches job listings from RemoteOK and filters by keywords.

        Retry behaviour:
            - Attempt 1: immediate
            - Attempt 2: after 2 s (on DNS / connection error)
            - Attempt 3: after 5 s

        Args:
            keywords: Target keywords (defaults to cfg.KEYWORD_WHITELIST)
            limit:    Maximum number of jobs to return

        Returns:
            List of standardized job dictionaries (empty list on total failure)
        """
        search_terms = [k.lower().strip() for k in (keywords or cfg.KEYWORD_WHITELIST)]
        results: List[Dict[str, Any]] = []

        headers = {
            "User-Agent": cfg.USER_AGENT,
            "Accept": "application/json",
        }

        log.info("🌐 [RemoteOK] Fetching listings from %s...", self.API_URL)

        last_exc: Optional[Exception] = None

        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                session = _build_session()
                response = session.get(
                    self.API_URL,
                    headers=headers,
                    timeout=cfg.REQUEST_TIMEOUT,
                )

                if response.status_code == 429:
                    wait = int(response.headers.get("Retry-After", 60))
                    log.warning(
                        "⚠️  [RemoteOK] Rate-limited (429). Respecting Retry-After: %ds. "
                        "Skipping remaining attempts.", wait
                    )
                    # Don't hammer the server — return empty and let scheduler try tomorrow
                    return results

                if response.status_code != 200:
                    log.warning(
                        "⚠️  [RemoteOK] HTTP %d on attempt %d/%d",
                        response.status_code, attempt, _MAX_ATTEMPTS,
                    )
                    raise requests.exceptions.HTTPError(
                        f"HTTP {response.status_code}", response=response
                    )

                data = response.json()
                if not isinstance(data, list):
                    log.warning("⚠️  [RemoteOK] Unexpected response format (expected list)")
                    return results

                # RemoteOK index 0 is API terms-of-service metadata
                job_items = [
                    item for item in data
                    if isinstance(item, dict) and "position" in item
                ]
                log.info("📊 [RemoteOK] Retrieved %d total listings from API", len(job_items))

                for item in job_items:
                    title       = str(item.get("position", "")).strip()
                    company     = str(item.get("company", "")).strip()
                    description = str(item.get("description", "")).strip()
                    url         = str(item.get("url", "")).strip()
                    location    = str(item.get("location", "Remote")).strip()
                    tags        = item.get("tags", [])
                    if not isinstance(tags, list):
                        tags = []

                    searchable = f"{title} {description} {' '.join(tags)}".lower()
                    if any(term in searchable for term in search_terms) and url:
                        salary = ""
                        min_sal = item.get("salary_min")
                        max_sal = item.get("salary_max")
                        if min_sal and max_sal:
                            salary = f"${min_sal:,} - ${max_sal:,} USD"

                        std_job = self.create_standard_job(
                            job_title=title,
                            company=company,
                            location=location or "Remote",
                            job_url=url,
                            job_description=description[:3000],
                            salary=salary,
                            tags=[str(t) for t in tags],
                        )
                        results.append(std_job)

                        if len(results) >= limit:
                            break

                log.info("✅ [RemoteOK] Filtered %d matching job listings", len(results))
                return results   # ← success, exit retry loop

            except requests.exceptions.ConnectionError as e:
                last_exc = e
                log.warning(
                    "⚠️  [RemoteOK] Connection error on attempt %d/%d: %s",
                    attempt, _MAX_ATTEMPTS, e,
                )
            except requests.exceptions.Timeout as e:
                last_exc = e
                log.warning(
                    "⚠️  [RemoteOK] Request timed out on attempt %d/%d",
                    attempt, _MAX_ATTEMPTS,
                )
            except requests.exceptions.RequestException as e:
                last_exc = e
                log.warning(
                    "⚠️  [RemoteOK] Request error on attempt %d/%d: %s",
                    attempt, _MAX_ATTEMPTS, e,
                )
            except Exception as e:
                last_exc = e
                log.error("❌ [RemoteOK] Unexpected error on attempt %d/%d: %s", attempt, _MAX_ATTEMPTS, e)

            # Back-off before next attempt (skip after last attempt)
            if attempt < _MAX_ATTEMPTS:
                delay = _BACKOFF_DELAYS[attempt - 1]
                log.info("⏳ [RemoteOK] Retrying in %ds (attempt %d/%d)...", delay, attempt + 1, _MAX_ATTEMPTS)
                time.sleep(delay)

        # All attempts exhausted
        log.error(
            "❌ [RemoteOK] All %d attempts failed. Last error: %s — "
            "Pipeline will continue with other portals.",
            _MAX_ATTEMPTS, last_exc,
        )
        return results
