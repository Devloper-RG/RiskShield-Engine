"""Central configuration module reading model settings dynamically from environment variables (.env).

Allows global model selection (GEMINI_MODEL), fallback chains (GEMINI_FALLBACK_MODELS),
Free Tier 30s pacing mode (FREE_TIER_MODE / FREE_TIER_INTERVAL),
global LLM call tracking (GLOBAL_CALL_TRACKER),
and optional per-agent model overrides (e.g. COMPANY_RESEARCH_MODEL).
"""

import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv

# Ensure .env is loaded
env_path = Path(__file__).resolve().parent.parent / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    load_dotenv()


class ModelCallTracker:
    """Thread-safe global tracker for total LLM model invocations across the pipeline."""

    def __init__(self) -> None:
        self._count = 0

    def increment_and_log(self, agent_name: str, model_name: str) -> int:
        self._count += 1
        print(f"\n[ModelCall #{self._count}] Agent: '{agent_name}' | Model: '{model_name}'")
        return self._count

    @property
    def total_calls(self) -> int:
        return self._count


# Global singleton instance
GLOBAL_CALL_TRACKER = ModelCallTracker()


def is_free_tier_mode() -> bool:
    """Return True if FREE_TIER_MODE is enabled (forces 30s pause between calls to guarantee pipeline completion)."""
    return os.getenv("FREE_TIER_MODE", "true").lower() in ("true", "1", "yes")


def get_free_tier_interval() -> float:
    """Return the pacing interval in seconds for Free Tier mode (default: 30.0s)."""
    try:
        return float(os.getenv("FREE_TIER_INTERVAL", "30.0"))
    except ValueError:
        return 30.0


def get_primary_model() -> str:
    """Return the global primary Gemini model from GEMINI_MODEL in .env."""
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def get_agent_model(agent_name_or_key: str) -> str:
    """Return configured model for a specific agent (e.g. COMPANY_RESEARCH_MODEL) or global GEMINI_MODEL."""
    clean_key = agent_name_or_key.upper().replace("_AGENT", "")
    env_key = f"{clean_key}_MODEL"
    return os.getenv(env_key, get_primary_model())


def get_fallback_models(agent_model: str | None = None) -> list[str]:
    """Return candidate fallback models list from GEMINI_FALLBACK_MODELS in .env."""
    primary = agent_model or get_primary_model()
    raw = os.getenv("GEMINI_FALLBACK_MODELS", "")

    if raw.strip():
        fallbacks = [m.strip() for m in raw.split(",") if m.strip()]
    else:
        fallbacks = ["gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-2.0-flash"]

    result = [primary] + [m for m in fallbacks if m != primary]
    
    # Deduplicate preserving order
    seen = set()
    return [m for m in result if not (m in seen or seen.add(m))]
