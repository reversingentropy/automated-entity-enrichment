"""
Job 2 -- Entity Extraction.

For every article Job 1 marked relevant but that has not been extracted yet:
read the page, ask Gemini which Singapore entities need knowledge base
updates, write them to `extracted_entities`, then mark the article processed.
The text is not kept; the pipeline stores what it extracted, not what it read.
A page that cannot be read is counted on the row and given up after three
nights.

A short queue is sent one article to a request. A longer one shares its
articles out over a set number of requests, several to each (the rule and
its numbers are in config/pipeline.toml, [extraction]). An article missing
from a several-article answer stays queued for the next run.

  python -m src.job2_extraction                      # full run (what CI does)
  python -m src.job2_extraction --limit 3 --dry-run  # scrape + extract, no writes
  python -m src.job2_extraction --limit 3            # process 3 articles

For extraction on another model in bulk, see src/backfill (prompts, ingest).
"""

import argparse
import sys
import time

from tqdm import tqdm

from src.job2_extraction.fetch import MAX_ATTEMPTS, fetch_unextracted_articles
from src.job2_extraction.prompt import articles_per_request, extract, extract_batch
from src.job2_extraction.scraper import ScrapeError, scrape_politely
from src.job2_extraction.update import build_rows, record_fetch_failure, save
from src.shared import gemini_client
from src.shared.config import SETTINGS
from src.shared.models import ExtractionResponse
from src.shared.supabase_client import column_exists


def write(article_id: int, response: ExtractionResponse, dry_run: bool, say) -> int | None:
    """One article's answer, written and marked processed. The rows written, or None if the write failed."""
    rows = build_rows(article_id, response)
    if column_exists("extracted_entities", "extraction_model"):
        for row in rows:
            row["extraction_model"] = gemini_client.LAST_MODEL
    for entity in response.entities:
        say(f"    {entity.entity_type:13} {entity.entity_name}")
        say(f"      {entity.summary}")
    if not rows:
        say("    no entities found")

    if dry_run:
        say(f"  Dry run: would write {len(rows)} entit(ies).")
        return len(rows)
    try:
        save(article_id, rows)
    except Exception as exc:
        say(f"  Write failed, leaving unprocessed: {exc}")
        return None
    say(f"  Wrote {len(rows)} entit(ies), marked processed.")
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.job2_extraction")
    parser.add_argument("--limit", type=int, default=None,
                        help="only process the first N queued articles")
    parser.add_argument("--dry-run", action="store_true",
                        help="scrape and extract, but write nothing")
    args = parser.parse_args(argv)

    articles = fetch_unextracted_articles(limit=args.limit)

    if not articles:
        print("No relevant articles awaiting extraction. Nothing to do.")
        return 0

    size = articles_per_request(len(articles), SETTINGS.extraction.target_requests,
                                SETTINGS.extraction.max_articles_per_request)
    groups = [articles[i:i + size] for i in range(0, len(articles), size)]
    print(f"Fetched {len(articles)} article(s) awaiting extraction"
          + (f": {size} to a request, {len(groups)} request(s)." if size > 1 else ".")
          + (" [DRY RUN -- nothing will be written]" if args.dry_run else ""))

    processed = 0
    entities_total = 0
    fetch_failed = 0
    failed = 0
    last_read: dict[str, float] = {}
    position = 0

    # disable=None hides the bar when output is not a terminal, so CI logs
    # stay readable while an interactive run gets a progress line.
    bar = tqdm(groups, unit="request", disable=None,
               bar_format="{n_fmt}/{total_fmt} |{bar}| {percentage:3.0f}% · {remaining} left")

    for index, group in enumerate(bar, start=1):
        # The pages are read now and kept only for the seconds between here and the write.
        read = []
        for article in group:
            position += 1
            bar.write(f"[{position}/{len(articles)}] id={article['id']} {(article.get('title') or '')[:66]}")
            try:
                read.append({**article, "text": scrape_politely(article["url"], last_read)})
            except ScrapeError as exc:
                attempts = article.get("fetch_attempts") or 0
                bar.write(f"  Could not read the page (attempt {attempts + 1} of "
                          f"{MAX_ATTEMPTS}): {exc}")
                if not args.dry_run:
                    record_fetch_failure(article["id"], attempts, str(exc))
                fetch_failed += 1
        if not read:
            continue

        try:
            if len(read) == 1:
                a = read[0]
                answers = {a["id"]: extract(a.get("title") or "", a["text"], a.get("pubDate"))}
            else:
                bar.write(f"  Sending {len(read)} articles in one request")
                answers = extract_batch(read)
        except Exception as exc:
            bar.write(f"  Extraction failed, leaving {len(read)} unprocessed: {exc}")
            failed += len(read)
            continue

        for a in read:
            if len(read) > 1:
                bar.write(f"  id={a['id']}")
            if a["id"] not in answers:
                bar.write("    not in the answer, left for the next run")
                failed += 1
                continue
            written = write(a["id"], answers[a["id"]], args.dry_run, bar.write)
            if written is None:
                failed += 1
                continue
            processed += 1
            entities_total += written

        if index < len(groups):
            time.sleep(SETTINGS.extraction.seconds_between_articles)

    verb = "Would process" if args.dry_run else "Processed"
    print(f"\n{verb} {processed}/{len(articles)} article(s), "
          f"{entities_total} entit(ies) extracted.")

    if fetch_failed:
        print(f"{fetch_failed} article(s) could not be read and will be retried next run.")
    if failed:
        print(f"{failed} article(s) failed extraction and will be retried next run.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
