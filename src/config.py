from pathlib import Path

MODEL = "claude-sonnet-4-20250514"
MODEL_FAST = "claude-haiku-4-5-20251001"
MAX_PAPERS = 30
SEMANTIC_SCHOLAR_RATE_LIMIT = 100  # per 5 min
API_TIMEOUT = 30  # seconds
MAX_RETRIES = 3

PROJECT_ROOT = Path(__file__).parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"
CACHE_DIR = OUTPUT_DIR / "cache"
LOG_DIR = OUTPUT_DIR / "logs"

for d in (OUTPUT_DIR, CACHE_DIR, LOG_DIR):
    d.mkdir(parents=True, exist_ok=True)
