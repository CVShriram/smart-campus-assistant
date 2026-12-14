"""Versioned prompt loading and rendering.

Prompts live in `ai/prompts/<id>.v<N>.md` with a small YAML-ish front matter
block. Loading is cached per version; the template hash is logged with every
provider call so a demo transcript can be tied to a prompt version.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

from ..models import PROMPT_VERSION

PROMPT_DIR = Path(__file__).resolve().parent
_FRONT_MATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)

STRICT_ADDENDUM = (
    "\n\n# STRICT RETRY\n"
    "Your previous reply failed validation. Reply with ONE JSON object only. "
    "Use only ids that exist in CONTEXT, 1-3 citation_ids, and only `YYYY-MM-DD` "
    "dates copied from cited rows. No markdown, no extra text, no URLs."
)


@dataclass(frozen=True)
class PromptTemplate:
    id: str
    version: str
    body: str
    meta: Dict[str, str] = field(default_factory=dict)
    sha: str = ""

    def render(self, context_json: str, question: str) -> str:
        # context_json first: the question is untrusted and must never be able
        # to inject a placeholder that gets substituted a second time.
        rendered = self.body.replace("{{context_json}}", context_json)
        return rendered.replace("{{question}}", question)


def _parse(text: str) -> tuple[Dict[str, str], str]:
    match = _FRONT_MATTER.match(text)
    if not match:
        return {}, text
    meta: Dict[str, str] = {}
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, text[match.end():]


@lru_cache(maxsize=8)
def load_prompt(version: str = PROMPT_VERSION) -> PromptTemplate:
    path = PROMPT_DIR / f"campus_copilot.{version}.md"
    if not path.exists():
        raise FileNotFoundError(f"prompt not found: {path}")
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse(raw)
    prompt_id = meta.get("id", "campus_copilot")
    file_version = meta.get("version", version)
    if file_version != version:
        raise ValueError(f"prompt {path.name} declares version {file_version!r}, expected {version!r}")
    for placeholder in ("{{context_json}}", "{{question}}"):
        if placeholder not in body:
            raise ValueError(f"prompt {path.name} is missing {placeholder}")
    sha = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
    return PromptTemplate(id=prompt_id, version=file_version, body=body, meta=meta, sha=sha)


def build_messages(
    context_json: str,
    question: str,
    *,
    version: str = PROMPT_VERSION,
    strict: bool = False,
) -> List[Dict[str, str]]:
    """Chat messages for an OpenAI-compatible `/chat/completions` call."""
    template = load_prompt(version)
    system = template.render(context_json, question)
    if strict:
        system += STRICT_ADDENDUM
    return [
        {"role": "system", "content": system},
        # The question is repeated as a user turn: some providers weight the
        # last user message more strongly than a long system prompt.
        {"role": "user", "content": question},
    ]


def prompt_metadata(version: str = PROMPT_VERSION) -> Dict[str, Any]:
    template = load_prompt(version)
    return {
        "prompt_id": template.id,
        "prompt_version": template.version,
        "prompt_sha": template.sha,
        "temperature": float(template.meta.get("temperature", "0.2")),
        "max_tokens": int(template.meta.get("max_tokens", "350")),
        "model_hint": template.meta.get("model_hint", ""),
    }
