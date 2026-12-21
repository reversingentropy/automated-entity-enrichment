"""Job 3 with several articles in one request: the prompt, the answer by article, and the run. Offline."""

import pytest

import src.job3_resolution.__main__ as job3
from src.job3_resolution import prompt
from src.shared.config import SETTINGS
from src.shared.models import ArticleResolutions, ResolutionBatch, ResolutionResponse

NICKY = {"entity_name": "Nicky Tan Ng Kuang", "entity_name_en": None, "entity_type": "PERSON",
         "summary": "Appointed inspector.", "evidence": "e", "fields": {}}


def match(name, uid):
    return {"article_entity_name": name, "entity_type": "PERSON", "resolution_action": "MATCH_AND_UPDATE",
            "matched_id": uid, "confidence": "high", "reasoning": "Same man.", "field_updates": []}


def test_a_several_article_prompt_leads_each_entity_with_its_article():
    out = prompt.render_batch({7: [prompt.build_entity_block(NICKY, [], "Megaspeed")],
                               9: [prompt.build_entity_block(NICKY, [], "Pemeriksa dilantik")]})
    assert out.count('"article_id": 7') == 1 and out.count('"article_id": 9') == 1
    assert "SEVERAL ARTICLES" in out and "come from 2 articles" in out


def test_a_several_article_answer_keeps_only_the_articles_that_were_sent(monkeypatch):
    answer = ResolutionBatch(articles=[
        ArticleResolutions(article_id=7, resolutions=[match("Nicky Tan Ng Kuang", "uid-1")]),
        ArticleResolutions(article_id=99, resolutions=[]),
        ArticleResolutions(article_id=7, resolutions=[])])
    monkeypatch.setattr(prompt, "generate_json", lambda **kw: answer)
    got = prompt.resolve_batch({7: [{}], 9: [{}]})
    assert list(got) == [7]                                  # 99 never sent; 9 left out
    assert got[7].resolutions[0].matched_id == "uid-1"       # the first answer for 7, not the empty repeat


@pytest.fixture
def run(monkeypatch):
    """Job 3 with the queue, search, model and database faked."""
    state = {"saved": {}, "batches": [], "singles": [], "answer": {}}
    monkeypatch.setattr(SETTINGS.resolution, "articles_per_request", 23)
    monkeypatch.setattr(SETTINGS.resolution, "seconds_between_articles", 0)
    monkeypatch.setattr(job3.time, "sleep", lambda s: None)
    monkeypatch.setattr(job3, "candidates_for", lambda e, year=None: [
        {"canonical_uid": "uid-1", "canonical_name": "Tan, Nicky Ng Kuang", "similarity": 1.0}])

    def batch(blocks):
        state["batches"].append(sorted(blocks))
        return {aid: ResolutionResponse(resolutions=r) for aid, r in state["answer"].items() if aid in blocks}

    def single(blocks):
        state["singles"].append(len(blocks))
        return ResolutionResponse(resolutions=[match("Nicky Tan Ng Kuang", "uid-1")])
    monkeypatch.setattr(job3, "resolve_batch", batch)
    monkeypatch.setattr(job3, "resolve", single)
    monkeypatch.setattr(job3, "save", lambda ids, rows: state["saved"].__setitem__(tuple(ids), rows))
    monkeypatch.setattr(job3, "column_exists", lambda table, column: False)

    def queue(*article_ids):
        articles = [{"article_id": a, "title": f"Article {a}", "year": 2026,
                     "entities": [{"id": a * 10, "article_id": a, **NICKY}]} for a in article_ids]
        monkeypatch.setattr(job3, "fetch_unresolved", lambda limit_articles=None: articles)
    state["queue"] = queue
    return state


def test_two_articles_naming_the_same_person_each_keep_their_own_answer(run):
    # Matched back by name across the whole request, the second Nicky Tan's
    # answer was taken for a repeat and dropped, and he showed as new.
    run["queue"](1, 2)
    run["answer"] = {1: [match("Nicky Tan Ng Kuang", "uid-1")], 2: [match("Nicky Tan Ng Kuang", "uid-1")]}
    assert job3.main([]) == 0
    assert run["batches"] == [[1, 2]] and run["singles"] == []
    for ids in ((10,), (20,)):
        assert run["saved"][ids][0]["resolution_action"] == "MATCH_AND_UPDATE"
        assert run["saved"][ids][0]["matched_uid"] == "uid-1"


def test_an_article_left_out_of_the_answer_stays_unresolved(run):
    run["queue"](1, 2, 3)
    run["answer"] = {1: [], 3: [match("Nicky Tan Ng Kuang", "uid-1")]}
    assert job3.main([]) == 1
    assert sorted(run["saved"]) == [(10,), (30,)]
    assert run["saved"][(10,)][0]["resolution_action"] == "CREATE_NEW"   # an empty answer: new, and recorded


def test_a_long_queue_is_split_into_requests_and_a_lone_article_goes_by_itself(run):
    run["queue"](*range(1, 25))                     # 24 waiting, 23 to a request: 23, then 1
    run["answer"] = {a: [] for a in range(1, 25)}
    assert job3.main([]) == 0
    assert run["batches"] == [sorted(range(1, 24))] and run["singles"] == [1]
    assert len(run["saved"]) == 24
