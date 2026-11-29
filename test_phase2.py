"""
test_phase2.py — Phase 2 Verification Test
===========================================
Run this script to verify Phase 2 is working correctly:

    python test_phase2.py

Expected output:
    ✅ .env file found
    ✅ config.py loaded successfully
    ✅ DRY_RUN = True  (safe mode — correct!)
    ✅ Score threshold = 6.0
    ✅ Database path is set
    ✅ Logs directory created
    ✅ logger.py working — log file created
    ✅ user_profile.json is valid JSON
    ✅ Phase 2 COMPLETE — all checks passed!
"""

import sys
import json
from pathlib import Path

# ── Colour helpers for terminal output ─────────────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
RESET  = "\033[0m"
BOLD   = "\033[1m"

passed = 0
failed = 0

def check(description: str, condition: bool, hint: str = ""):
    global passed, failed
    if condition:
        print(f"  {GREEN}✅ {description}{RESET}")
        passed += 1
    else:
        print(f"  {RED}❌ {description}{RESET}")
        if hint:
            print(f"     {YELLOW}→ Hint: {hint}{RESET}")
        failed += 1


print(f"\n{BOLD}{'='*55}{RESET}")
print(f"{BOLD}  Phase 2 Verification Test{RESET}")
print(f"{BOLD}{'='*55}{RESET}\n")

# ── Test 1: .env file exists ────────────────────────────────────────────────
env_path = Path(".env")
check(
    ".env file found",
    env_path.exists(),
    "Run: copy .env.template .env  — then fill in your keys"
)

# ── Test 2: .env.template exists ───────────────────────────────────────────
check(
    ".env.template file found",
    Path(".env.template").exists(),
    "File should have been created by Phase 2 setup"
)

# ── Test 3: requirements.txt exists ────────────────────────────────────────
check(
    "requirements.txt found",
    Path("requirements.txt").exists(),
    "File should have been created by Phase 2 setup"
)

# ── Test 4: config.py imports and loads ────────────────────────────────────
try:
    from config import cfg
    check("config.py imported successfully", True)
    check(
        "DRY_RUN is True (safe mode)",
        cfg.DRY_RUN is True,
        "Change DRY_RUN=true in your .env file"
    )
    check(
        f"Score threshold = {cfg.SCORE_THRESHOLD}",
        isinstance(cfg.SCORE_THRESHOLD, float),
        "Check SCORE_THRESHOLD in .env file"
    )
    check(
        "DB_PATH is configured",
        cfg.DB_PATH is not None,
        "Check DB_PATH in .env file"
    )
    check(
        "GEMINI_API_KEY is set",
        bool(cfg.GEMINI_API_KEY) and not cfg.GEMINI_API_KEY.startswith("your_"),
        "Add your Gemini API key to .env file"
    )
    check(
        "GMAIL_ADDRESS is set",
        bool(cfg.GMAIL_ADDRESS) and not cfg.GMAIL_ADDRESS.startswith("your"),
        "Add your Gmail address to .env file"
    )
except Exception as e:
    check(f"config.py import failed: {e}", False)

# ── Test 5: Logs directory created ─────────────────────────────────────────
check(
    "logs/ directory exists",
    Path("logs").is_dir(),
    "Run: mkdir logs"
)

# ── Test 6: logger.py works ────────────────────────────────────────────────
try:
    from logger import get_logger
    log = get_logger("phase2_test")
    log.info("Phase 2 test log entry — logger is working!")
    check("logger.py imported and working", True)
    check(
        "Log file created",
        Path("logs/app.log").exists(),
        "Logger should auto-create logs/app.log"
    )
except Exception as e:
    check(f"logger.py failed: {e}", False)

# ── Test 7: user_profile.json is valid JSON ─────────────────────────────────
try:
    with open("user_profile.json", encoding="utf-8") as f:
        profile = json.load(f)
    check("user_profile.json is valid JSON", True)
    check(
        "user_profile.json has 'target_roles' key",
        "target_roles" in profile,
        "Edit user_profile.json and add target_roles list"
    )
    check(
        "user_profile.json has 'technical_skills' key",
        "technical_skills" in profile,
        "Edit user_profile.json and add technical_skills section"
    )
except Exception as e:
    check(f"user_profile.json failed: {e}", False)

# ── Test 8: .gitignore protects secrets ────────────────────────────────────
try:
    with open(".gitignore") as f:
        gitignore_content = f.read()
    check(
        ".gitignore contains '.env'",
        ".env" in gitignore_content,
        ".env should be listed in .gitignore"
    )
    check(
        ".gitignore contains '*.db'",
        "*.db" in gitignore_content,
        "*.db should be listed in .gitignore"
    )
except Exception as e:
    check(f".gitignore check failed: {e}", False)

# ── Summary ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}{'='*55}{RESET}")
total = passed + failed
print(f"  Results: {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET} out of {total} checks")

if failed == 0:
    print(f"\n  {GREEN}{BOLD}✅ Phase 2 COMPLETE — All checks passed!{RESET}")
    print(f"  {GREEN}Ready to proceed to Phase 3: SQLite Database.{RESET}")
elif failed <= 2:
    print(f"\n  {YELLOW}{BOLD}⚠️  Phase 2 mostly complete — fix the failed checks above.{RESET}")
    print(f"  {YELLOW}Most likely you just need to fill in your .env file.{RESET}")
else:
    print(f"\n  {RED}{BOLD}❌ Phase 2 incomplete — please fix the errors above.{RESET}")

print(f"{BOLD}{'='*55}{RESET}\n")

sys.exit(0 if failed == 0 else 1)
