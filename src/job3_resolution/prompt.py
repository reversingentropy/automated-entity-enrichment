"""Build the resolution prompt, for one article or several, and validate the answer."""

import json
from pathlib import Path

from src.shared.field_rules import inject
from src.shared.config import SETTINGS
from src.shared.gemini_client import generate_json
from src.shared.models import ResolutionBatch, ResolutionResponse

PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "resolution.txt"

# Fields the model does not need. Dropping them keeps candidate blocks, which
# dominate the prompt, as small as they can usefully be.
DROP_FROM_CANDIDATE = ("matched_uid", "matched_language", "canonical_type")

# Appended when a request carries several articles. Worded exactly as it was
# tested (21 Dec 2026, docs/design.md); the AI Studio export sends it too.
BATCH_NOTE = """

==================================================
THIS TIME: SEVERAL ARTICLES
==================================================

The entities above come from {n} articles; each carries its "article_id". Resolve every entity exactly as
described, against its own candidates only, and group the answer by article:
{{"articles": [{{"article_id": <article_id>, "resolutions": [ ...each exactly as in OUTPUT FORMAT above... ]}}]}}
Give every article an entry, with "resolutions": [] when every entity in it is simply new.
"""


def load_prompt() -> str:
    return inject(PROMPT_PATH.read_text(encoding="utf-8"))


def build_entity_block(entity: dict, candidates: list[dict],
                       article_title: str = "") -> dict:
    """One entity plus the candidates retrieved for it."""
    return {
        "article_title": article_title,
        "entity_name": entity["entity_name"],
        "entity_name_en": entity.get("entity_name_en"),
        "entity_type": entity["entity_type"],
        "summary": entity.get("summary"),
        "evidence": entity.get("evidence"),
        "fields": entity.get("fields") or {},
        "candidates": [
            {k: v for k, v in c.items() if k not in DROP_FROM_CANDIDATE}
            for c in candidates
        ],
    }


def render(blocks: list[dict]) -> str:
    return load_prompt().replace(
        "{article_entities}", json.dumps(blocks, ensure_ascii=False, indent=2))


def render_batch(blocks_by_article: dict[int, list[dict]]) -> str:
    """Several articles' entity blocks, each led by its article_id, then BATCH_NOTE."""
    blocks = [{"article_id": aid, **b} for aid, bs in blocks_by_article.items() for b in bs]
    return render(blocks) + BATCH_NOTE.format(n=len(blocks_by_article))


def resolve(blocks: list[dict]) -> ResolutionResponse:
    """
    Resolve one article's entities.

    The prompt returns entries only for entities that matched or need flagging;
    anything omitted is understood to be new.
    """
    return generate_json(
        model=SETTINGS.resolution.models,
        prompt=render(blocks),
        schema=ResolutionResponse,
        thinking_level=SETTINGS.resolution.thinking,
    )


def resolve_batch(blocks_by_article: dict[int, list[dict]]) -> dict[int, ResolutionResponse]:
    """
    Resolve several articles' entities in one request.

    Returns each article's answer by id, so that it is matched back to that
    article's entities alone: two articles naming the same person each keep
    their own answer. An id the answer invents is dropped; an article it
    leaves out is absent, for the caller to leave unresolved. An article
    answered twice keeps its first answer.
    """
    answer = generate_json(
        model=SETTINGS.resolution.models,
        prompt=render_batch(blocks_by_article),
        schema=ResolutionBatch,
        thinking_level=SETTINGS.resolution.thinking,
    )
    found: dict[int, ResolutionResponse] = {}
    for a in answer.articles:
        if a.article_id in blocks_by_article:
            found.setdefault(a.article_id, ResolutionResponse(resolutions=a.resolutions))
    return found
