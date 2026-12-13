"""Malay and Tamil put through the pipeline's Gemini steps for the evaluation (src/eval/sea.py), with the model calls faked."""

import json
from types import SimpleNamespace

import pytest

from src.eval import sea

BODY = "Encik Ahmad dilantik sebagai pengerusi baharu persatuan itu pada Isnin. " + "Ayat seterusnya. " * 40


def _archive(path, per_year):
    lines = []
    for lang, years in per_year.items():
        for year, n in years.items():
            for i in range(n):
                lines.append({"url": f"https://x/{lang}/{year}/{i}", "lang": lang, "title": f"{lang} {year} {i}",
                              "published": f"{year}-05-01T08:00:00+08:00", "text": BODY})
    lines.append({**lines[0]})                                                        # collected twice
    lines.append({"url": "https://x/ms/short", "lang": "ms", "title": "t", "published": "2020-01-01", "text": "pendek"})
    lines.append({"url": "https://x/zh/1", "lang": "zh", "title": "t", "published": "2020-01-01", "text": BODY})
    path.write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")


@pytest.fixture
def drawn(tmp_path):
    _archive(tmp_path / "a.jsonl", {"ms": {"2019": 300, "2020": 100}, "ta": {"2024": 50, "2025": 150}})
    out = sea.draw(tmp_path / "a.jsonl", tmp_path / "sea", {"ms": 40, "ta": 20})
    return tmp_path / "sea", out


def test_the_sample_is_each_language_drawn_by_year_in_proportion_from_readable_articles_once(drawn):
    folder, out = drawn
    rows = [json.loads(x) for x in (folder / "dataset.jsonl").open(encoding="utf-8")]
    assert out["headlines"]["ms"]["years"] == {"2019": [300, 30], "2020": [100, 10]}
    assert out["headlines"]["ta"]["years"] == {"2024": [50, 5], "2025": [150, 15]}
    assert out["headlines"]["ms"]["unreadable"] == 1 and {r["lang"] for r in rows} == {"ms", "ta"}
    assert sorted(r["id"] for r in rows) == list(range(1, 61)) and len({r["url"] for r in rows}) == 60
    # the summary the feed would carry: the article's first sentence
    assert rows[0]["description"] == "Encik Ahmad dilantik sebagai pengerusi baharu persatuan itu pada Isnin."
    with pytest.raises(SystemExit):
        sea.draw(folder.parent / "a.jsonl", folder, {"ms": 40, "ta": 20})


def _fake(calls):
    def relevance(batch):
        calls.append(("relevance", len(batch)))
        return {a["id"]: "a new chairman" for a in batch if a["id"] % 4 == 0}, "gemini-test"

    def extraction(a):
        calls.append(("extraction", a["id"]))
        return ([] if a["id"] % 8 == 0 else [{"entity_name": "Ahmad", "entity_type": "PERSON", "fields": {}}]), "gemini-test"

    def resolution(a, entities):
        calls.append(("resolution", a["id"]))
        rows = [{"extracted_id": e["id"], "resolution_action": "MATCH_AND_UPDATE", "matched_uid": "u1"} for e in entities]
        return rows, {str(e["id"]): [{"canonical_uid": "u1"}] for e in entities}, "gemini-test"
    return {"relevance": relevance, "extraction": extraction, "resolution": resolution}


SETTINGS = SimpleNamespace(relevance=SimpleNamespace(batch_size=10, seconds_between_batches=0),
                           extraction=SimpleNamespace(seconds_between_articles=0),
                           resolution=SimpleNamespace(seconds_between_articles=0))


def test_a_run_stops_at_its_requests_keeps_every_answer_and_carries_on_next_time(drawn, monkeypatch):
    folder, _ = drawn
    monkeypatch.setattr(sea, "ARTICLES", 3)
    calls = []
    first = sea.Run(folder, requests=5, ask=_fake(calls), pause=lambda s: None)
    assert first.go(SETTINGS) is False and len(calls) == 5
    # four Malay batches of ten, then the first Tamil one; nothing else was asked
    assert [c[0] for c in calls] == ["relevance"] * 5
    assert len(json.loads((folder / "relevance.json").read_text())) == 50

    calls.clear()
    second = sea.Run(folder, requests=100, ask=_fake(calls), pause=lambda s: None)
    assert second.go(SETTINGS) is True
    assert [c for c in calls if c[0] == "relevance"] == [("relevance", 10)]       # only the Tamil batch still owed
    plan = json.loads((folder / "draw.json").read_text())
    for lang in ("ms", "ta"):
        ids = plan["extraction"][lang]["ids"]
        kept = [k for k, v in json.loads((folder / "relevance.json").read_text()).items() if v["relevant"]]
        assert len(ids) == 3 and all(str(i) in kept for i in ids)               # drawn from what relevance kept
    ext = json.loads((folder / "extraction.json").read_text())
    res = json.loads((folder / "resolution.json").read_text())
    assert len(ext) == 6 and set(res) == {k for k, v in ext.items() if v["entities"]}   # no names, no request
    assert all(r["rows"][0]["extracted_id"] == int(k) * 100 for k, r in res.items())
    assert sea.remaining(second.data, second.plan, second.answers) == {}

    calls.clear()
    assert sea.Run(folder, requests=100, ask=_fake(calls), pause=lambda s: None).go(SETTINGS) is True and not calls
