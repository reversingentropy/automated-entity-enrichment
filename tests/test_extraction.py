"""Job 2: how many articles go in one request, the several-article prompt, and the run that sends them. Offline."""

import pytest

import src.job2_extraction.__main__ as job2
from src.job2_extraction import prompt, scraper, update
from src.shared.config import SETTINGS
from src.shared.models import ArticleEntities, ExtractionBatch, ExtractionResponse

ENTITY = {"entity_name": "Masjid Al-Islah", "entity_name_en": "Al-Islah Mosque", "entity_type": "ORGANISATION",
          "summary": "The mosque reopened.", "evidence": "Masjid Al-Islah dibuka semula.", "evidence_en": "It reopened.",
          "fields": {}, "confidence": "high", "role": "subject"}


@pytest.mark.parametrize("waiting, expected", [
    (1, 1), (3, 1), (5, 1),       # a quiet night: one to a request
    (6, 2), (12, 3), (25, 5),     # a queue: shared out over five requests
    (40, 5), (500, 5),            # never more than five to one
])
def test_one_article_to_a_request_until_the_queue_outgrows_the_target(waiting, expected):
    assert prompt.articles_per_request(waiting, target_requests=5, most=5) == expected


def test_a_several_article_prompt_heads_each_with_its_id_and_its_own_date():
    out = prompt.render_batch([
        {"id": 7, "title": "Masjid dibuka", "pubDate": "2026-10-18T07:00:00+08:00", "text": "Body seven."},
        {"id": 9, "title": "Lain", "pubDate": "2016-03-04", "text": "Body nine."},
    ])
    assert "=== ARTICLE 7 ===\nPublished: 2026-10-18\nMasjid dibuka\n\nBody seven." in out
    assert "=== ARTICLE 9 ===\nPublished: 2016-03-04\nLain\n\nBody nine." in out
    assert "not one article but 2" in out and "as fully as you would" in out
    assert "\nArticle:" not in out                 # the one-article marker is gone
    assert out.index("DATES.") < out.index("=== ARTICLE 7 ===")


def test_a_several_article_answer_keeps_only_the_articles_that_were_sent(monkeypatch):
    first = dict(ENTITY)
    again = {**ENTITY, "entity_name": "Second answer"}
    answer = ExtractionBatch(articles=[ArticleEntities(article_id=1, entities=[first]),
                                       ArticleEntities(article_id=99, entities=[first]),
                                       ArticleEntities(article_id=1, entities=[again])])
    monkeypatch.setattr(prompt, "generate_json", lambda **kw: answer)
    got = prompt.extract_batch([{"id": 1, "title": "t", "text": "x"}, {"id": 2, "title": "t", "text": "y"}])
    assert list(got) == [1]                        # 99 was never sent; 2 was left out
    assert got[1].entities[0].entity_name == "Masjid Al-Islah"   # the first answer for 1, not the repeat


@pytest.fixture
def run(monkeypatch):
    """Job 2 with the queue, pages, model and database faked; five to a request at most."""
    state = {"saved": [], "batches": [], "singles": [], "failures": [], "pauses": [], "leave_out": set()}
    monkeypatch.setattr(SETTINGS.extraction, "target_requests", 5)
    monkeypatch.setattr(SETTINGS.extraction, "max_articles_per_request", 5)
    monkeypatch.setattr(SETTINGS.extraction, "seconds_between_articles", 0)
    monkeypatch.setattr(scraper.time, "sleep", state["pauses"].append)

    def scrape(url):
        if url.endswith("/gone"):
            raise scraper.ScrapeError("404")
        return f"text of {url}"
    monkeypatch.setattr(scraper, "scrape", scrape)

    def batch(read):
        state["batches"].append([a["id"] for a in read])
        return {a["id"]: ExtractionResponse(entities=[ENTITY]) for a in read if a["id"] not in state["leave_out"]}

    def single(title, text, published=None):
        state["singles"].append(text)
        return ExtractionResponse(entities=[ENTITY])
    monkeypatch.setattr(job2, "extract_batch", batch)
    monkeypatch.setattr(job2, "extract", single)
    monkeypatch.setattr(job2, "save", lambda article_id, rows: state["saved"].append(article_id))
    monkeypatch.setattr(job2, "record_fetch_failure", lambda i, attempts, err: state["failures"].append(i))
    monkeypatch.setattr(job2, "column_exists", lambda table, column: False)
    monkeypatch.setattr(update, "column_exists", lambda table, column: False)

    def queue(*ids, gone=()):
        articles = [{"id": i, "title": f"Headline {i}", "pubDate": "2026-12-21",
                     "url": f"https://www.beritaharian.sg/singapura/{'gone' if i in gone else i}"} for i in ids]
        monkeypatch.setattr(job2, "fetch_unextracted_articles", lambda limit=None: articles)
    state["queue"] = queue
    return state


def test_a_quiet_night_sends_each_article_on_its_own(run):
    run["queue"](1, 2, 3)
    assert job2.main([]) == 0
    assert run["batches"] == [] and len(run["singles"]) == 3 and run["saved"] == [1, 2, 3]


def test_a_queue_is_shared_out_and_an_article_left_out_of_the_answer_stays_queued(run):
    # Seven waiting: two to a request. Article 3's page cannot be read, which
    # leaves 4 alone in its request; the answer for 5 and 6 leaves out 5.
    run["queue"](1, 2, 3, 4, 5, 6, 7, gone={3})
    run["leave_out"].add(5)
    assert job2.main([]) == 1
    assert run["batches"] == [[1, 2], [5, 6]]
    assert run["singles"] == ["text of https://www.beritaharian.sg/singapura/4",
                              "text of https://www.beritaharian.sg/singapura/7"]
    assert run["saved"] == [1, 2, 4, 6, 7] and run["failures"] == [3]
    # Every page after the first from the same site waited for the one before.
    assert sum(1 for p in run["pauses"] if p > scraper.PAUSE - 1) == 6


def test_unreadable_pages_alone_do_not_fail_the_run(run):
    run["queue"](1, 2, 3, gone={2})
    assert job2.main([]) == 0
    assert run["saved"] == [1, 3] and run["failures"] == [2]


def test_short_page_error_reports_html_length_and_title(monkeypatch):
    class FakeResponse:
        text = "<html><head><title>Just a moment...</title></head><body></body></html>"
        def raise_for_status(self): pass
    monkeypatch.setattr(scraper.httpx, "get", lambda *a, **kw: FakeResponse())
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape("https://www.straitstimes.com/example")
    msg = str(exc.value)
    assert "only 0 chars" in msg and "html=" in msg and "Just a moment..." in msg
