"""Settings, read once from the environment (.env)."""
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://repairs:repairs@localhost:5432/repairs")
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "repair_calls")

# Any provider with an OpenAI-compatible API works: Mistral, Groq, OpenRouter, a local Ollama...
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_PER_MINUTE = int(os.getenv("LLM_PER_MINUTE") or 0)  # free plans have a speed limit. 0 = no limit

SLOTS = ["09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00"]
MAX_CALL_ATTEMPTS = 2   # no answer twice -> a person takes over
MAX_WRONG_KEYS = 2
MAX_UNCLEAR = 2         # ask again once, then a person takes over
MAX_DETAIL_TURNS = 8    # a call can never go on for ever


def tomorrow() -> date:
    return (datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(days=1)).date()
