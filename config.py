"""
config.py — Centralized Configuration Module
=============================================
Purpose:
    This is the SINGLE SOURCE OF TRUTH for all settings in the project.
    Every other module imports from here. If you need to change a setting,
    you change it in ONE place — here — and it updates everywhere.

How it works:
    1. python-dotenv reads your .env file and loads values into os.environ
    2. We read each value using os.getenv() with safe default fallbacks
    3. All settings are exposed as a Config dataclass instance

Usage in other modules:
    from config import cfg

    print(cfg.GEMINI_API_KEY)
    print(cfg.DB_PATH)
    print(cfg.DRY_RUN)
"""

import os
import logging
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

# ── Step 1: Locate and load the .env file ──────────────────────────────────
# Path(__file__) gives the absolute path of THIS file (config.py)
# .parent gives the directory it lives in (the project root)
# We look for .env in the project root directory.
PROJECT_ROOT = Path(__file__).parent.resolve()
ENV_FILE = PROJECT_ROOT / ".env"

# load_dotenv() reads the .env file and injects its key=value pairs into
# os.environ so we can read them with os.getenv() below.
# override=True means .env values override any system environment variables.
load_dotenv(dotenv_path=ENV_FILE, override=True)

# On cloud hosts (e.g. Render), Playwright browsers installed into .playwright/
# during build are preserved at runtime if PLAYWRIGHT_BROWSERS_PATH points there.
_LOCAL_PW_DIR = PROJECT_ROOT / ".playwright"
if _LOCAL_PW_DIR.exists() and not os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(_LOCAL_PW_DIR)


@dataclass
class Config:
    """
    Centralized configuration class.

    All settings are read from environment variables (loaded from .env).
    Default values provide safe fallbacks for missing settings.

    Attributes are grouped by their feature area for readability.
    """

    # ── Project Root ────────────────────────────────────────────────────────
    # Absolute path to project directory. Used to build all sub-paths safely.
    PROJECT_ROOT: Path = field(default_factory=lambda: PROJECT_ROOT)

    # ── Google Gemini API ────────────────────────────────────────────────────
    # Required for job scoring (Node 04) and email generation (Node 06).
    GEMINI_API_KEY: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "")
    )
    # Gemini model to use. gemini-1.5-flash is the most reliable for v0.8.x SDK.
    GEMINI_MODEL: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    )

    # ── Gmail SMTP + IMAP ───────────────────────────────────────────────────
    # Required for sending cold emails (Node 06) and reading replies (Node 09).
    GMAIL_ADDRESS: str = field(
        default_factory=lambda: os.getenv("GMAIL_ADDRESS", "")
    )
    GMAIL_APP_PASSWORD: str = field(
        default_factory=lambda: os.getenv("GMAIL_APP_PASSWORD", "")
    )
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 465        # Port 465 uses SSL. Port 587 uses TLS (STARTTLS).
    IMAP_HOST: str = "imap.gmail.com"
    IMAP_PORT: int = 993        # Port 993 is the standard IMAP over SSL port.

    # ── Candidate Info ──────────────────────────────────────────────────────
    # Where to deliver your daily HTML summary report email.
    CANDIDATE_EMAIL: str = field(
        default_factory=lambda: os.getenv("CANDIDATE_EMAIL", "")
    )

    # ── Database ────────────────────────────────────────────────────────────
    # Absolute path to the SQLite .db file.
    # We use PROJECT_ROOT / "data/agent_memory.db" to build an absolute path.
    DB_PATH: Path = field(
        default_factory=lambda: PROJECT_ROOT / os.getenv("DB_PATH", "data/agent_memory.db")
    )

    # Path to your resume PDF — attached to cold emails.
    RESUME_PATH: Path = field(
        default_factory=lambda: PROJECT_ROOT / "data" / "resumes" / "resume.pdf"
    )

    # Path to candidate profile JSON — used for LLM scoring context.
    PROFILE_PATH: Path = field(
        default_factory=lambda: PROJECT_ROOT / "user_profile.json"
    )

    # ── LLM Scoring ─────────────────────────────────────────────────────────
    # Jobs scoring BELOW this 0-10 threshold are skipped entirely.
    SCORE_THRESHOLD: float = field(
        default_factory=lambda: float(os.getenv("SCORE_THRESHOLD", "6.0"))
    )
    # Max number of top-scored jobs to actually apply to per run.
    MAX_APPLICATIONS_PER_RUN: int = field(
        default_factory=lambda: int(os.getenv("MAX_APPLICATIONS_PER_RUN", "5"))
    )
    # Max cold emails to send per run (prevents spam flags on Gmail).
    MAX_EMAILS_PER_RUN: int = field(
        default_factory=lambda: int(os.getenv("MAX_EMAILS_PER_RUN", "10"))
    )

    # ── Safety: Dry-Run Mode ─────────────────────────────────────────────────
    # DRY_RUN = True  → Agent runs the full pipeline but takes NO real actions.
    #                   It logs what it WOULD have done. Safe for testing.
    # DRY_RUN = False → Real mode. Applications sent. Emails sent. Be careful!
    DRY_RUN: bool = field(
        default_factory=lambda: os.getenv("DRY_RUN", "true").lower() == "true"
    )

    # ── Scheduler ───────────────────────────────────────────────────────────
    # Time to trigger the agent pipeline (HH:MM, 24-hour IST).
    SCHEDULE_TIME: str = field(
        default_factory=lambda: os.getenv("SCHEDULE_TIME", "09:00")
    )

    # ── Flask Dashboard ──────────────────────────────────────────────────────
    FLASK_PORT: int = field(
        default_factory=lambda: int(os.getenv("FLASK_PORT", "5000"))
    )
    FLASK_DEBUG: bool = field(
        default_factory=lambda: os.getenv("FLASK_DEBUG", "false").lower() == "true"
    )

    # ── Web Scraping (Responsible Automation) ───────────────────────────────
    # Seconds to wait between HTTP requests. Prevents getting IP-banned.
    REQUEST_DELAY_SECONDS: float = field(
        default_factory=lambda: float(os.getenv("REQUEST_DELAY_SECONDS", "2.5"))
    )
    # HTTP request timeout in seconds.
    REQUEST_TIMEOUT: int = 15
    # Rotate this User-Agent to look like a real browser to job portals.
    USER_AGENT: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )

    # ── Logs ────────────────────────────────────────────────────────────────
    # Where to store the daily rotating log file.
    LOG_DIR: Path = field(
        default_factory=lambda: PROJECT_ROOT / "logs"
    )
    LOG_FILE: Path = field(
        default_factory=lambda: PROJECT_ROOT / "logs" / "app.log"
    )
    # Logging level: DEBUG → INFO → WARNING → ERROR → CRITICAL
    LOG_LEVEL: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")
    )

    # ── Job Filtering ────────────────────────────────────────────────────────
    # Only consider jobs containing these keywords in title or description.
    # (Case-insensitive matching used in filter_node.py)
    KEYWORD_WHITELIST: list = field(default_factory=lambda: [
        "python", "machine learning", "ml", "ai", "deep learning",
        "data science", "data analyst", "nlp", "computer vision",
        "langchain", "langgraph", "generative ai", "llm",
        "pytorch", "tensorflow", "scikit-learn", "flask", "fastapi",
        "junior", "fresher", "entry level", "graduate", "intern",
        "associate", "trainee",
    ])
    # Exclude jobs matching these patterns — too senior or irrelevant.
    KEYWORD_BLACKLIST: list = field(default_factory=lambda: [
        "senior", "lead", "principal", "director", "vp", "head of",
        "manager", "architect", "5+ years", "7+ years", "10+ years",
        "php", "ruby", "wordpress", "salesforce", "sap",
        "sales", "bpo", "telecalling", "telecaller",
        "c#", ".net", "java developer", "ios", "android",
    ])

    def validate(self) -> bool:
        """
        Validates that all required secrets are present.

        Returns:
            bool: True if config is valid, False otherwise.

        Raises:
            Warning log for each missing required field.
        """
        logger = logging.getLogger(__name__)
        is_valid = True

        required_fields = {
            "GEMINI_API_KEY": self.GEMINI_API_KEY,
            "GMAIL_ADDRESS": self.GMAIL_ADDRESS,
            "GMAIL_APP_PASSWORD": self.GMAIL_APP_PASSWORD,
            "CANDIDATE_EMAIL": self.CANDIDATE_EMAIL,
        }

        for field_name, value in required_fields.items():
            if not value or value.startswith("your_"):
                logger.warning(
                    "⚠️  Missing required config: %s — "
                    "Please fill it in your .env file.",
                    field_name
                )
                is_valid = False

        if not self.RESUME_PATH.exists():
            logger.warning(
                "⚠️  Resume PDF not found at: %s — "
                "Cold emails will not include an attachment.",
                self.RESUME_PATH
            )

        return is_valid

    def summary(self) -> str:
        """Returns a human-readable config summary for startup logging."""
        return (
            f"\n{'=' * 55}\n"
            f"  Autonomous AI Job Application Agent\n"
            f"  Configuration Summary\n"
            f"{'=' * 55}\n"
            f"  Mode         : {'🔵 DRY-RUN (safe — no real actions)' if self.DRY_RUN else '🔴 LIVE (real applications & emails!)'}\n"
            f"  Gemini Model : {self.GEMINI_MODEL}\n"
            f"  Score Cutoff : {self.SCORE_THRESHOLD}/10\n"
            f"  Gmail        : {self.GMAIL_ADDRESS or 'NOT SET'}\n"
            f"  Schedule     : {self.SCHEDULE_TIME} IST daily\n"
            f"  Dashboard    : http://localhost:{self.FLASK_PORT}\n"
            f"  Database     : {self.DB_PATH}\n"
            f"  Logs         : {self.LOG_FILE}\n"
            f"{'=' * 55}"
        )


# ── Singleton: One global instance used by the entire project ───────────────
# Every other module does: from config import cfg
# This ensures all modules share the SAME config object.
cfg = Config()
