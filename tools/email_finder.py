"""
tools/email_finder.py — HR Email Discovery & Waterfall Verification
===================================================================
Feature F5: HR Email Discovery (Assignment Section 03, Page 6)

Waterfall Strategy:
    1. Local Cache Lookup:
       - Checks SQLite hr_contacts table for previously verified contacts for the domain.
    2. Pattern-Based Permutation Generation:
       - Generates standard recruiter patterns:
         * hr@{domain}
         * careers@{domain}
         * talent@{domain}
         * jobs@{domain}
         * hiring@{domain}
         * recruitment@{domain}
    3. DNS MX Record Validation (dnspython):
       - Queries DNS for mail exchange (MX) records.
       - Guarantees the target domain is configured to receive emails before dispatching.
       - Prevents bounced emails from degrading candidate email sender reputation.
"""

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import dns.resolver

from database.db_manager import DatabaseManager
from logger import get_logger

log = get_logger(__name__)


class EmailFinder:
    """
    Discovers and validates recruiter email addresses for company domains.
    """

    COMMON_HR_PREFIXES = [
        "careers",
        "hr",
        "talent",
        "jobs",
        "hiring",
        "recruitment",
        "people"
    ]

    def __init__(self, db: Optional[DatabaseManager] = None):
        self.db = db or DatabaseManager()

    @staticmethod
    def extract_domain(company_name: str, job_url: str = "") -> str:
        """
        Derives a clean company domain name from company name or job URL.
        """
        # If job URL is from the company's own site
        if job_url:
            parsed = urlparse(job_url)
            host = parsed.netloc.lower()
            # If not a major aggregator portal, use the host
            if not any(portal in host for portal in ["linkedin", "internshala", "remoteok", "naukri", "indeed"]):
                host_clean = host.replace("www.", "")
                if "." in host_clean:
                    return host_clean

        # Fallback to sanitized company name domain
        clean_name = re.sub(r"[^a-zA-Z0-9]", "", company_name).lower()
        return f"{clean_name}.com"

    def validate_mx_record(self, domain: str) -> bool:
        """
        Validates whether the domain has active DNS MX records.
        """
        try:
            records = dns.resolver.resolve(domain, "MX", lifetime=5)
            if records and len(records) > 0:
                log.debug("✅ [MX Check] Domain '%s' has %d active MX records", domain, len(records))
                return True
        except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.Timeout, dns.exception.DNSException) as e:
            log.debug("⚠️  [MX Check] Domain '%s' MX lookup failed: %s", domain, e)
        except Exception as e:
            log.debug("⚠️  [MX Check] Unexpected error validating domain '%s': %s", domain, e)

        return False

    def find_hr_emails(self, company_name: str, job_url: str = "") -> List[Dict[str, Any]]:
        """
        Executes the email discovery waterfall for a target company.

        Returns:
            List of candidate email dicts with verification status.
        """
        domain = self.extract_domain(company_name, job_url)
        log.info("🔍 [Email Finder] Searching HR contacts for '%s' (Domain: %s)...", company_name, domain)

        # 1. Check local cache in SQLite hr_contacts
        cached = self.db.get_hr_contacts_by_domain(domain)
        if cached:
            log.info("💾 [Email Finder] Found %d cached HR contacts in SQLite", len(cached))
            return cached

        # 2. Check MX record for domain
        has_mx = self.validate_mx_record(domain)
        verified_flag = 1 if has_mx else 0

        # 3. Generate standard recruiter patterns
        discovered = []
        for prefix in self.COMMON_HR_PREFIXES[:3]:
            candidate_email = f"{prefix}@{domain}"
            contact_data = {
                "company": company_name,
                "company_domain": domain,
                "hr_name": f"{company_name} Talent Team",
                "hr_email": candidate_email,
                "source": "pattern",
                "verified": verified_flag
            }
            # Cache in SQLite
            self.db.save_hr_contact(contact_data)
            discovered.append(contact_data)

        log.info("✅ [Email Finder] Generated %d pattern contacts (MX Valid: %s)", len(discovered), has_mx)
        return discovered
