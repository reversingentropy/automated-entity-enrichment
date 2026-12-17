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


HAND = {
    "relevance_prompt": lambda a: sea.relevance_alone(a, "Rules.\nOUTPUT INSTRUCTIONS:\nA JSON list of ids."),
    "extraction_prompt": lambda a: f"Names in article {a['id']}?",
    "extraction_result": lambda aid, text: json.loads(text)["entities"],
    "candidates": lambda a, entities: {e["id"]: [{"canonical_uid": "u1"}] for e in entities},
    "resolution_prompt": lambda a, entities, found: f"Match the {len(entities)} name(s) of article {a['id']}",
    "resolution_result": lambda text, entities, found: [
        {"extracted_id": e["id"], "resolution_action": "MATCH_AND_UPDATE", "matched_uid": found[e["id"]][0]["canonical_uid"]}
        for e in entities if json.loads(text)["same"]],
}
HAND_SETTINGS = SimpleNamespace(relevance=SimpleNamespace(batch_size=10, models=["model-r"]),
                                extraction=SimpleNamespace(models=["model-e"]),
                                resolution=SimpleNamespace(models=["model-m"]))


def _rows(folder):
    with (folder / sea.CSV).open(encoding="utf-8-sig", newline="") as f:
        return list(sea.csv.DictReader(f))


def _answer(folder, answer_for, column="answer", to=None):
    """
    Add the answers as a tool would: a column of its own, named as it likes, or with no heading at all, and a
    status column after it; saved over the CSV, or under another name.
    """
    key = json.loads((folder / sea.CSV_KEY).read_text())
    rows = _rows(folder)
    with (to or folder / sea.CSV).open("w", encoding="utf-8-sig", newline="") as f:
        out = sea.csv.writer(f)
        out.writerow(sea.COLUMNS + ([column, "row_processing_status"] if column else []))
        for row in rows:
            out.writerow([row[c] for c in sea.COLUMNS] + [answer_for(row, key[sea.row_key(row)])]
                         + (["SUCCESS"] if column else []))


def test_the_csv_asks_what_a_run_would_a_step_at_a_time_and_takes_back_only_answers_that_pass(drawn, monkeypatch):
    folder, _ = drawn
    monkeypatch.setattr(sea, "ARTICLES", 3)
    go = lambda: sea.by_hand(folder, HAND, HAND_SETTINGS)

    # first, relevance only: one headline a row, the pipeline's rules asking for True or False
    got = go()
    rows = _rows(folder)
    assert got["rows"] == {"relevance": 60} and list(rows[0]) == sea.COLUMNS
    assert rows[0]["prompt"].startswith("Rules.\n\nOUTPUT INSTRUCTIONS:\nAnswer with one word only: True")
    assert "A JSON list" not in rows[0]["prompt"] and '"title": "ms ' in rows[0]["prompt"] and "answer" not in rows[0]
    assert (rows[0]["task"], rows[0]["language"], rows[0]["source"], rows[0]["model"]) == \
        ("relevance", "Malay", "Berita Harian", "model-r (by hand)")
    assert rows[-1]["language"] == "Tamil" and rows[-1]["source"] == "Tamil Murasu"

    # True or False, however it is written; one answer is neither
    last = rows[-1]["id"]
    assert last.isdigit() and sea.row_key(rows[-1]) == f"relevance-{last}"
    def relevance(row, k):
        if row["id"] == last:
            return "Sorry, I cannot help with that."
        return "`True`" if k["id"] % 4 == 0 else "false."
    answered = folder / "output_2026-12-17_at_12.18.csv"
    _answer(folder, relevance, column="Gemini output", to=answered)
    got = sea.by_hand(folder, HAND, HAND_SETTINGS, answers=answered)
    assert got["kept"] == 59 and list(got["problems"]) == [f"relevance-{last}"]
    answered = json.loads((folder / "relevance.json").read_text())
    assert len(answered) == 59
    assert all(v["model"] == "model-r (by hand)" and v["batch"] == 1 and v["relevant"] == (int(i) % 4 == 0)
               for i, v in answered.items())
    # Malay is done, so its extraction rows follow; the Tamil row that failed comes back empty, with why
    rows = _rows(folder)
    assert got["rows"] == {"relevance": 1, "extraction": 3}
    again = next(r for r in rows if r["task"] == "relevance" and r["id"] == last)
    assert again["note"].startswith("Answer not taken")
    assert all(r["language"] == "Malay" and r["model"] == "model-e (by hand)" for r in rows if r["task"] == "extraction")
    assert (folder / "prompts-previous.csv").exists()

    # then extraction, and matching for the articles that had names
    def everything(row, k):
        if k["step"] == "relevance":
            return "True" if k["id"] % 4 == 0 else "False"
        if k["step"] == "extraction":
            return json.dumps({"entities": [] if k["id"] % 8 == 0 else [{"entity_name": "Ahmad", "entity_type": "PERSON"}]})
        return json.dumps({"same": True})
    for column in ("answer", None, "response", "answer"):      # a tool that writes the answer with no heading, too
        _answer(folder, everything, column)
        got = go()
    assert got["rows"] == {} and _rows(folder) == []
    run = sea.Run(folder, ask={})
    assert sea.remaining(run.data, run.plan, run.answers) == {}
    res = run.answers["resolution"]
    assert res and all(v["model"] == "model-m (by hand)" and v["rows"][0]["matched_uid"] == "u1" for v in res.values())
    assert set(res) == {k for k, v in run.answers["extraction"].items() if v["entities"]}


def test_a_matching_row_already_handed_out_keeps_its_records_when_the_csv_is_written_again(drawn, monkeypatch):
    folder, _ = drawn
    monkeypatch.setattr(sea, "ARTICLES", 3)
    looked = []
    steps = {**HAND, "candidates": lambda a, entities: looked.append(a["id"]) or
             {e["id"]: [{"canonical_uid": f"u{len(looked)}"}] for e in entities},
             "resolution_prompt": lambda a, entities, found: json.dumps({str(e): c for e, c in found.items()})}
    go = lambda: sea.by_hand(folder, steps, HAND_SETTINGS)
    go()
    names = lambda row, k: ("True" if k["id"] % 4 == 0 else "False") if k["step"] == "relevance" else \
        json.dumps({"entities": [{"entity_name": "Ahmad", "entity_type": "PERSON"}]})
    for _ in range(3):
        _answer(folder, names)
        go()
    first = {r["id"]: r["prompt"] for r in _rows(folder) if r["task"] == "matching"}
    searched = len(looked)
    go()                                             # written again, the database since changed
    assert len(looked) == searched and first
    assert {r["id"]: r["prompt"] for r in _rows(folder) if r["task"] == "matching"} == first


def test_two_runs_at_once_add_to_each_others_answers_rather_than_write_over_them(drawn):
    folder, _ = drawn
    a = sea.Run(folder, requests=1, ask=_fake([]), pause=lambda s: None)
    b = sea.Run(folder, requests=1, ask=_fake([]), pause=lambda s: None)
    b.answers["relevance"]["999"] = {"relevant": True, "reason": "kept by the CSV meanwhile", "model": "by hand"}
    b._keep("relevance")
    a.go(SETTINGS)                                   # loaded before b kept its answer
    kept = json.loads((folder / "relevance.json").read_text())
    assert "999" in kept and len(kept) == 11


def test_their_sheet_rows_take_every_kept_headline_and_pair_and_weigh_each_up_to_what_was_collected(drawn, monkeypatch):
    import random

    from src.eval.sheets import by_year
    folder, _ = drawn
    monkeypatch.setattr(sea, "ARTICLES", 3)
    monkeypatch.setattr(sea, "DROPPED", 4)
    assert not sea.Sheets(folder).ready                       # nothing joins the sheets until every answer is in
    assert sea.Run(folder, requests=100, ask=_fake([]), pause=lambda s: None).go(SETTINGS)
    s = sea.Sheets(folder)
    assert s.ready

    rows, groups = s.relevance(random.Random(1), by_year)
    sheet = [r for r, _ in rows]
    key = [k for _, k in rows]
    assert "app_said" not in sheet[0] and sheet[0]["relevant"] == "" and sheet[0]["source"] in sea.SOURCES.values()
    for lang, collected in (("ms", 400), ("ta", 200)):       # 40 and 20 drawn, each standing for 10 collected
        mine = [k for k in key if k["language"] == lang]
        kept = [a for a in s.data.values() if a["lang"] == lang and a["id"] % 4 == 0]
        assert {k["url"] for k in mine if k["app_said"]} == {a["url"] for a in kept}      # every kept headline
        assert sum(not k["app_said"] for k in mine) == 4
        assert all(k["weight"] == 10 for k in mine if k["app_said"])
        assert abs(sum(k["weight"] for k in mine) - collected) < 0.01                     # all of it, put back
        assert groups[f"kept-{lang}"]["population"] == 10 * len(kept)
    assert {k["asked_with"] for k in key} == {10}

    articles, texts, _ = s.extraction()
    assert len(articles) == 6 and set(texts) == {x["article"]["url"] for x in articles}
    named = [x for x in articles if x["names"]]
    assert all(e["id"] == x["article"]["id"] * 100 for x in named for e in x["names"])

    pairs = s.matching(lambda shown: shown)
    assert {p["id"] for p in pairs} == {sea.MATCH_ID + e["id"] for x in named for e in x["names"]}
    assert all(p["side"] == "matched" and p["uid"] == "u1" for p in pairs)
    weight = {x["article"]["id"]: x["weight"] for x in articles}
    assert all(p["weight"] == weight[p["article"]["id"]] for p in pairs)
