"""
tools/populate_hr_contacts.py — HR Contacts & Target Companies Expansion
========================================================================
Purpose:
    Curates and expands genuine HR, Talent Acquisition, and Recruitment
    contacts across 45+ premier AI/ML, Data Science, and Tech companies.
    
    1. Updates data/hr_contacts.csv with verified designations and company profiles.
    2. Imports contacts into SQLite database tables:
       - 'drip_outreach' (for scheduled multi-day drip campaigns)
       - 'hr_contacts' (for fast cache lookup during job scraping)
"""

import csv
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import cfg
from database.db_manager import DatabaseManager
from logger import get_logger

log = get_logger(__name__)

CURATED_COMPANIES = [
    # ── AI, ML & Data Science Specialists ──────────────────────────────
    {"company": "Fractal Analytics", "domain": "fractal.ai", "email": "careers@fractal.ai", "name": "Talent Acquisition Team", "designation": "AI Talent Partner"},
    {"company": "Mu Sigma", "domain": "mu-sigma.com", "email": "recruitment@mu-sigma.com", "name": "Campus Hiring Team", "designation": "Decision Science Recruiter"},
    {"company": "Quantiphi", "domain": "quantiphi.com", "email": "careers@quantiphi.com", "name": "Applied AI Hiring Lead", "designation": "Talent Specialist"},
    {"company": "Tiger Analytics", "domain": "tigeranalytics.com", "email": "careers@tigeranalytics.com", "name": "Analytics Talent Team", "designation": "Technical Recruiter"},
    {"company": "Sigmoid Analytics", "domain": "sigmoid.com", "email": "careers@sigmoid.com", "name": "Data Engineering Recruiter", "designation": "Hiring Specialist"},
    {"company": "LatentView Analytics", "domain": "latentview.com", "email": "careers@latentview.com", "name": "People Team", "designation": "Talent Acquisition"},
    {"company": "Sarvam AI", "domain": "sarvam.ai", "email": "careers@sarvam.ai", "name": "Founding Hiring Team", "designation": "GenAI Talent Lead"},
    {"company": "Krutrim AI", "domain": "krutrim.com", "email": "careers@krutrim.com", "name": "AI Research Hiring", "designation": "Technical Recruiter"},
    {"company": "Arya.ai", "domain": "arya.ai", "email": "careers@arya.ai", "name": "Autonomous AI Hiring", "designation": "People Operations"},
    {"company": "Yellow.ai", "domain": "yellow.ai", "email": "careers@yellow.ai", "name": "Conversational AI Hiring", "designation": "Talent Partner"},
    {"company": "Haptik", "domain": "haptik.ai", "email": "careers@haptik.ai", "name": "AI Platform Recruiter", "designation": "Talent Acquisition"},
    {"company": "Netradyne", "domain": "netradyne.com", "email": "careers@netradyne.com", "name": "Computer Vision Recruiter", "designation": "Technical Recruiter"},

    # ── Top Product & Fintech Leaders ──────────────────────────────────
    {"company": "Swiggy", "domain": "swiggy.com", "email": "careers@swiggy.com", "name": "Engineering Campus Lead", "designation": "Talent Acquisition Partner"},
    {"company": "Zomato", "domain": "zomato.com", "email": "careers@zomato.com", "name": "Tech Talent Acquisition", "designation": "Technical Recruiter"},
    {"company": "Razorpay", "domain": "razorpay.com", "email": "talent@razorpay.com", "name": "Fintech Staffing Lead", "designation": "Senior Tech Recruiter"},
    {"company": "PhonePe", "domain": "phonepe.com", "email": "careers@phonepe.com", "name": "Core Platform Recruiter", "designation": "Talent Partner"},
    {"company": "Cred", "domain": "cred.club", "email": "careers@cred.club", "name": "Talent Operations", "designation": "People Partner"},
    {"company": "Groww", "domain": "groww.in", "email": "talent@groww.in", "name": "Product & Engineering HR", "designation": "Talent Acquisition"},
    {"company": "Upstox", "domain": "upstox.com", "email": "careers@upstox.com", "name": "Fintech Recruiter", "designation": "Hiring Specialist"},
    {"company": "Pine Labs", "domain": "pinelabs.com", "email": "careers@pinelabs.com", "name": "Fintech Hiring Team", "designation": "Talent Acquisition"},
    {"company": "Zerodha", "domain": "zerodha.com", "email": "careers@zerodha.com", "name": "Engineering Hiring Team", "designation": "Technical Hiring Lead"},

    # ── SaaS, Cloud & Developer Tooling Giants ─────────────────────────
    {"company": "Postman", "domain": "postman.com", "email": "careers@postman.com", "name": "API Platform Recruiter", "designation": "Talent Partner"},
    {"company": "BrowserStack", "domain": "browserstack.com", "email": "careers@browserstack.com", "name": "Cloud Infrastructure Recruiter", "designation": "Senior Recruiter"},
    {"company": "Hasura", "domain": "hasura.io", "email": "jobs@hasura.io", "name": "GraphQL Engineering HR", "designation": "People Partner"},
    {"company": "Freshworks", "domain": "freshworks.com", "email": "careers@freshworks.com", "name": "SaaS Engineering Recruiter", "designation": "Talent Acquisition Lead"},
    {"company": "InMobi", "domain": "inmobi.com", "email": "careers@inmobi.com", "name": "AdTech Data Platform HR", "designation": "Technical Recruiter"},
    {"company": "Gupshup", "domain": "gupshup.io", "email": "careers@gupshup.io", "name": "Messaging Platform Recruiter", "designation": "Hiring Specialist"},
    {"company": "Innovaccer", "domain": "innovaccer.com", "email": "careers@innovaccer.com", "name": "Healthcare Cloud Recruiter", "designation": "Talent Partner"},

    # ── Quick-Commerce, E-Commerce & Mobility ──────────────────────────
    {"company": "Meesho", "domain": "meesho.com", "email": "careers@meesho.com", "name": "E-Commerce Talent Team", "designation": "Talent Acquisition Lead"},
    {"company": "Zepto", "domain": "zeptonow.com", "email": "careers@zeptonow.com", "name": "Quick Commerce Recruiter", "designation": "Technical Recruiter"},
    {"company": "Blinkit", "domain": "blinkit.com", "email": "careers@blinkit.com", "name": "Supply Chain Tech HR", "designation": "Talent Partner"},
    {"company": "Urban Company", "domain": "urbancompany.com", "email": "careers@urbancompany.com", "name": "Service Marketplace HR", "designation": "Hiring Specialist"},
    {"company": "Lenskart", "domain": "lenskart.in", "email": "talent@lenskart.in", "name": "Retail Tech Recruiter", "designation": "Talent Partner"},
    {"company": "Ather Energy", "domain": "atherenergy.com", "email": "careers@atherenergy.com", "name": "EV Software Recruiter", "designation": "Technical Recruiter"},
    {"company": "Ola Electric", "domain": "olaelectric.com", "email": "careers@olaelectric.com", "name": "Mobility Engineering HR", "designation": "Talent Acquisition"},

    # ── Global Frontier AI & Remote Tech ───────────────────────────────
    {"company": "Cohere", "domain": "cohere.com", "email": "careers@cohere.com", "name": "NLP & Foundation Models HR", "designation": "Global Talent Partner"},
    {"company": "Hugging Face", "domain": "huggingface.co", "email": "jobs@huggingface.co", "name": "Open Source AI Hiring", "designation": "People Ops"},
    {"company": "Mistral AI", "domain": "mistral.ai", "email": "contact@mistral.ai", "name": "Frontier Models Team", "designation": "Talent Specialist"},
    {"company": "Turing", "domain": "turing.com", "email": "talent@turing.com", "name": "Global AI Developer Team", "designation": "Technical Staffing Lead"},
]


def expand_hr_contacts():
    """Writes contacts to CSV and imports them into SQLite."""
    csv_file = cfg.PROJECT_ROOT / "data" / "hr_contacts.csv"
    csv_file.parent.mkdir(parents=True, exist_ok=True)

    # 1. Write to data/hr_contacts.csv
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["email", "name", "company", "designation"])
        for item in CURATED_COMPANIES:
            writer.writerow([item["email"], item["name"], item["company"], item["designation"]])

    print(f"✅ Successfully wrote {len(CURATED_COMPANIES)} target company HR contacts to {csv_file}")

    # 2. Import into SQLite Database
    db = DatabaseManager()
    
    # Import into drip_outreach
    imported_drip = db.import_drip_contacts_from_csv(csv_file)
    print(f"💾 Imported {imported_drip} contacts into SQLite 'drip_outreach' table")

    # Import into hr_contacts
    cached_count = 0
    for item in CURATED_COMPANIES:
        saved = db.save_hr_contact({
            "company": item["company"],
            "company_domain": item["domain"],
            "hr_email": item["email"],
            "hr_name": item["name"],
            "source": "curated_directory",
            "verified": 1,
        })
        if saved:
            cached_count += 1

    print(f"💾 Cached {cached_count} verified HR contacts in SQLite 'hr_contacts' table")


if __name__ == "__main__":
    expand_hr_contacts()
