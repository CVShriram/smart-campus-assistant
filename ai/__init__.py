"""Grounded Campus Copilot - AI capability module (Task 5.4).

Public entry point for the FastAPI backend:

    from ai import build_context, get_service

    context = build_context(rows)                      # rows for the JWT user
    result = get_service().ask(user_id, question, context)
    return result.to_api()                             # {answer_text, mode, ...}

Environment variables (all optional except the key):
    GROQ_API_KEY              server-side key; absent => labelled fallback
    GROQ_BASE_URL             default https://api.groq.com/openai/v1
    GROQ_MODEL                default openai/gpt-oss-20b
    GROQ_TIMEOUT_SECONDS      default 8     (per attempt)
    GROQ_TOTAL_BUDGET_SECONDS default 9     (hard cap per completion)
    GROQ_MAX_RETRIES          default 1
    GROQ_MAX_TOKENS           default 350
    GROQ_TEMPERATURE          default 0.2
    GROQ_RESPONSE_FORMAT      json_object | none
    AI_MODE                   auto | demo | live   (demo never calls provider)
    AI_FORCE_FALLBACK         0 | 1                (QA switch for AC-C3-04)
    AI_BUDGET_SECONDS         default 10
    AI_CACHE_TTL_SECONDS      default 300
    AI_RATE_LIMIT_PER_MIN     default 10

No secret is ever read from code, logged or returned. See `ai/README.md`.
"""

from __future__ import annotations

__version__ = "1.0.0"

from .context import build_context, context_stats, demo_rows, load_context_file
from .groq_client import Completion, GroqClient, GroqConfig, ProviderError
from .models import (
    PROMPT_VERSION,
    AskResult,
    Card,
    Citation,
    ContextBundle,
    ContextError,
)
from .service import AssistantService, AssistantSettings, ask, get_service

__all__ = [
    "AssistantService",
    "AssistantSettings",
    "AskResult",
    "Card",
    "Citation",
    "Completion",
    "ContextBundle",
    "ContextError",
    "GroqClient",
    "GroqConfig",
    "PROMPT_VERSION",
    "ProviderError",
    "ask",
    "build_context",
    "context_stats",
    "demo_rows",
    "get_service",
    "load_context_file",
]
