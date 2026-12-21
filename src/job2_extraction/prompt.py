"""Build the extraction prompt, for one article or several, and validate Gemini's answer."""

from pathlib import Path

from src.shared.field_rules import inject
from src.shared.config import SETTINGS
from src.shared.gemini_client import generate_json
from src.shared.models import ExtractionBatch, ExtractionResponse

PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "extraction.txt"

# Appended to the one-article instructions when a request carries several.
# The "as fully as" sentence answers the one cost the five-article test showed
# (21 Dec 2026): descriptions came back 27% shorter than the same articles
# sent one at a time. It was added after that test and is not yet measured.
BATCH_NOTE = """

---

This time there is not one article but {n}, below, each headed "=== ARTICLE <number> ===". Do everything above for
each article on its own: an entity belongs to the article it was found in, its evidence is a sentence copied from
that article, and each article's dates are read against its own "Published" line. Write each article's entities,
summaries and descriptions as fully as you would if it were the only article: sharing a request is no reason to say less.

Answer with one JSON object that groups the entities by article:
{{"articles": [{{"article_id": <the number after ARTICLE>, "entities": [ ...each exactly as in the output format above... ]}}]}}
Give every article an entry, with "entities": [] when it has none.
"""


def load_prompt() -> str:
    return inject(PROMPT_PATH.read_text(encoding="utf-8"))


def render(title: str, article_text: str, published: str | None = None) -> str:
    """
    Combine the prompt template with one article.

    prompts/extraction.txt ends on a bare "Article:" marker, so
    the headline and body are appended directly after it, with the
    publication date first. Without it every "on Tuesday" and "last year" in
    an article from 2016 is a guess, and every dated field in TTE asks for a
    year.
    """
    when = f"Published: {str(published)[:10]}\n" if published else ""
    return f"{load_prompt()}\n{when}{title}\n\n{article_text}"


def render_batch(articles: list[dict]) -> str:
    """
    The same instructions for several articles: each headed with its id and
    its own publication date, the "Article:" marker dropped, and BATCH_NOTE
    between the two. Each article dict carries id, title, pubDate and text.
    """
    instructions = load_prompt().rstrip()
    if instructions.endswith("Article:"):
        instructions = instructions[:-len("Article:")].rstrip()
    blocks = []
    for a in articles:
        when = f"Published: {str(a['pubDate'])[:10]}\n" if a.get("pubDate") else ""
        blocks.append(f"=== ARTICLE {a['id']} ===\n{when}{a.get('title') or ''}\n\n{a['text']}\n")
    return instructions + BATCH_NOTE.format(n=len(articles)) + "\n" + "\n".join(blocks)


def articles_per_request(waiting: int, target_requests: int, most: int) -> int:
    """
    One article to a request while `waiting` fits in `target_requests`
    requests; beyond that, the queue shared out over that many requests, never
    more than `most` to one. Always at least one.
    """
    return max(1, min(most, -(-waiting // target_requests)))


def extract(title: str, article_text: str, published: str | None = None) -> ExtractionResponse:
    """Extract entities from a single article."""
    return generate_json(
        model=SETTINGS.extraction.models,
        prompt=render(title, article_text, published),
        schema=ExtractionResponse,
        thinking_level=SETTINGS.extraction.thinking,
    )


def extract_batch(articles: list[dict]) -> dict[int, ExtractionResponse]:
    """
    Extract entities from several articles in one request.

    Returns each article's answer by id. An id the answer invents is dropped;
    an article the answer leaves out is simply absent, for the caller to leave
    queued. An article answered twice keeps its first answer.
    """
    answer = generate_json(
        model=SETTINGS.extraction.models,
        prompt=render_batch(articles),
        schema=ExtractionBatch,
        thinking_level=SETTINGS.extraction.thinking,
    )
    sent = {a["id"] for a in articles}
    found: dict[int, ExtractionResponse] = {}
    for a in answer.articles:
        if a.article_id in sent:
            found.setdefault(a.article_id, ExtractionResponse(entities=a.entities))
    return found
