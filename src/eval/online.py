"""
The three labelled sheets, labelled on the desk's Evaluation page instead of in Excel.

    python -m src.eval online publish      # the sheets' rows to the page (sql/19_evaluation.sql)
    python -m src.eval online publish --drop-labels   # the same, when labels sit on rows a new draw drops
    python -m src.eval online pull         # the labels back, as the returned sheets score reads
    python -m src.eval online results      # score them, and show the report on the page

The rows go up from the same .xlsx files the team would otherwise fill in, and
nothing of the app's answers goes with them: those stay in the key files on
this PC, so the page cannot show a labeller what they are grading. The labels
come back as one returned sheet per labeller, in the folder and the format
`python -m src.eval score` has always read, so the scoring is unchanged.

The extraction sheet carries only each article's headline, and a missed name
cannot be spotted from a headline, so the articles' text goes up with them:
fetched once, ten seconds apart, when the sheet is drawn (sheets.readable) and
kept beside the sheets; `publish` fetches only what is still missing, and
`--no-fetch` publishes with what is kept. An article whose page will not give
its text, most behind a paywall, stays on the sheet, and its text is pasted in
by hand on 3-extraction-texts-to-fill.xlsx, which `publish` reads.

A new draw replaces the one before it: `publish` takes off the page every
row the sheets no longer hold, so two draws never mix (the first rows of
each sheet are everyone's, by their place on the sheet). A label goes with
its row, so when labels sit on rows being taken off, `publish` changes
nothing unless told `--drop-labels`, and then saves them to a file beside
the sheets first.
"""

import contextlib
import io
import json
import re
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd

from src.shared.outlets import lang_of  # noqa: F401  (the sheets and the scoring take it from here)

CJK = re.compile(r"[一-鿿]")
TASKS = ("relevance", "matching", "extraction")
STEMS = {"relevance": "1-relevance", "matching": "2-matching", "extraction": "3-extraction"}
TEXTS = "3-extraction-texts.json"
# The extraction articles whose page would not give its text, most behind a paywall: their text pasted in by hand.
TO_FILL = "3-extraction-texts-to-fill.xlsx"
SECONDS_BETWEEN_PAGES = 10     # the crawl delay the news sites ask for
# What a row may carry up: the key files' columns never do (tests/test_eval_online.py).
KEY_COLUMNS = {"app_said", "app_said_same", "stratum", "side", "weight", "script", "entity_id", "article_id"}
# The field a value belongs to: "Founder: Chng Siew Hern · Description: …" (sheets._fields_line, extraction rows).
FIELD = re.compile(r"\s·\s(?=[A-Z][^:·]{0,60}: )")


def fields(line: str) -> list[list[str]]:
    """'Country: Singapore · Founder: Chng Siew Hern' as [['Country', 'Singapore'], ['Founder', 'Chng Siew Hern']]."""
    out = []
    for part in FIELD.split(str(line or "").strip()):
        key, sep, value = part.partition(": ")
        if part.strip():
            out.append([key.strip(), value.strip()] if sep else ["", part.strip()])
    return out


def _rows(folder: Path, task: str) -> pd.DataFrame:
    return pd.read_excel(folder / f"{STEMS[task]}.xlsx", sheet_name="rows", dtype=str, keep_default_na=False)


def items(folder: str | Path = "data/eval", texts: dict[str, str] | None = None) -> list[dict]:
    """Every row of the three sheets as the page shows it: (task, item, ord, lang, body)."""
    folder, texts = Path(folder), texts or {}
    out = []
    for n, r in enumerate(_rows(folder, "relevance").itertuples(), 1):
        out.append({"task": "relevance", "item": r.url, "ord": n, "lang": lang_of(r.url),
                    "body": {"url": r.url, "source": r.source, "published": r.published,
                             "title": r.title, "description": r.description}})
    for n, r in enumerate(_rows(folder, "matching").itertuples(), 1):
        lang = getattr(r, "language", "") or ("zh" if CJK.search(r.evidence) else "en")
        out.append({"task": "matching", "item": str(r.id), "ord": n, "lang": lang,
                    "body": {"name": r.name, "name_en": r.name_in_english, "evidence": r.evidence,
                             "article": r.article, "url": r.url, "tte_id": r.tte_id, "tte_name": r.tte_name,
                             "tte_fields": fields(r.tte_fields)}})
    # One row per name and a blank row closing each article; the page shows the article once.
    articles: dict[str, dict] = {}
    for r in _rows(folder, "extraction").itertuples():
        a = articles.setdefault(r.article_url, {"url": r.article_url, "lang": r.language or "en",
                                                "title": r.article, "names": []})
        if r.entity.strip() and r.entity not in {x["entity"] for x in a["names"]}:
            a["names"].append({"entity": r.entity, "type": r.type, "fields": fields(r.fields), "evidence": r.evidence})
    for n, a in enumerate(articles.values(), 1):
        out.append({"task": "extraction", "item": a["url"], "ord": n, "lang": a.pop("lang"),
                    "body": {**a, "text": texts.get(a["url"], "")}})
    return out


def fetch_texts(folder: str | Path = "data/eval", fetch=None, pause: float = SECONDS_BETWEEN_PAGES) -> dict[str, str]:
    """The extraction articles' text, fetched once and kept beside the sheets; a page that fails stays blank."""
    if fetch is None:
        from src.job2_extraction.scraper import scrape as fetch
    folder = Path(folder)
    path = folder / TEXTS
    kept = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    urls = [u for u in dict.fromkeys(_rows(folder, "extraction").article_url) if u and not kept.get(u)]
    for n, url in enumerate(urls):
        if n:
            time.sleep(pause)
        try:
            kept[url] = fetch(url)
        except Exception as exc:
            print(f"  could not fetch {url}: {exc}")
        path.write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
    return kept


def write_to_fill(folder: str | Path, articles: list[dict]) -> Path | None:
    """
    The sheet for pasting in by hand the text of articles whose page would not give it: url, language,
    published, headline and an empty text column. Text already pasted into an earlier copy is kept. No
    sheet, and any old one removed, when every article has its text.
    """
    path = Path(folder) / TO_FILL
    before = filled(folder)
    if not articles:
        path.unlink(missing_ok=True)
        return None
    rows = pd.DataFrame([{**a, "text": before.get(a["url"], "")} for a in articles],
                        columns=["url", "language", "published", "headline", "text"])
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        pd.DataFrame({"what to do": [
            "These articles' pages would not give their text, most because of a paywall. For each, paste the "
            "article's full text, from its headline to its last line, into 'text': from the paper's site while "
            "signed in, or from NewsLink or PressReader. Then publish: python -m src.eval online publish --no-fetch"
        ]}).to_excel(writer, sheet_name="start here", index=False)
        rows.to_excel(writer, sheet_name="rows", index=False)
    return path


def filled(folder: str | Path) -> dict[str, str]:
    """The text pasted in on the to-fill sheet, by url; rows still empty left out."""
    path = Path(folder) / TO_FILL
    if not path.exists():
        return {}
    rows = pd.read_excel(path, sheet_name="rows", dtype=str, keep_default_na=False)
    return {r.url: r.text.strip() for r in rows.itertuples() if r.text.strip()}


def with_filled(folder: str | Path, texts: dict[str, str]) -> dict[str, str]:
    """The articles' text, fetched or pasted in by hand: the hand's text where the page gave none."""
    out = dict(texts)
    for url, text in filled(folder).items():
        if not (out.get(url) or "").strip():
            out[url] = text
    return out


def dropped(have: list[dict], rows: list[dict]) -> list[tuple[str, str]]:
    """The (task, item) pairs on the page that the sheets no longer hold."""
    keep = {(r["task"], r["item"]) for r in rows}
    return sorted({(h["task"], h["item"]) for h in have} - keep)


def publish(folder: str | Path = "data/eval", fetch: bool = True, drop_labels: bool = False) -> dict[str, int] | None:
    """
    Put the rows where the Evaluation page reads them, in place of any earlier draw. A row the sheets still
    hold is updated and keeps its labels; a row they no longer hold is taken off first, with its labels.
    When it has any, nothing changes (None) unless `drop_labels`, and those labels are saved to a file
    beside the sheets before anything is taken off.
    """
    import datetime as dt

    from src.eval.guide import stale
    from src.shared.pagination import fetch_all
    from src.shared.supabase_client import get_client
    for line in stale():
        print("  Note: " + line)
    cached = Path(folder) / TEXTS
    texts = fetch_texts(folder) if fetch else json.loads(cached.read_text(encoding="utf-8")) if cached.exists() else {}
    rows = items(folder, with_filled(folder, texts))
    client = get_client()
    have = fetch_all(lambda: client.from_("eval_items").select("task,item").order("task").order("item"), order="")
    gone = dropped(have, rows)
    if gone:
        off = set(gone)
        labelled = [r for r in fetch_all(lambda: client.from_("eval_labels").select("*")
                                          .order("task").order("item").order("labeller"), order="")
                    if (r["task"], r["item"]) in off]
        if labelled and not drop_labels:
            print(f"Nothing published: {len(labelled)} label(s) sit on rows of the earlier draw that these sheets "
                  f"no longer hold. To save them to a file and take them off with their rows, run again with --drop-labels.")
            return None
        if labelled:
            saved = Path(folder) / f"dropped-labels-{dt.datetime.now():%Y-%m-%d-%H%M%S}.json"
            saved.write_text(json.dumps(labelled, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"Saved the {len(labelled)} label(s) on rows being taken off to {saved}.")
        for task in TASKS:
            keys = [item for t, item in gone if t == task]
            for start in range(0, len(keys), 50):       # links are long: 50 keep the request well under its limit
                client.from_("eval_items").delete().eq("task", task).in_("item", keys[start:start + 50]).execute()
        print(f"Took off {len(gone)} row(s) of the earlier draw: "
              + ", ".join(f"{t} {sum(1 for x, _ in gone if x == t)}" for t in TASKS) + ".")
    for start in range(0, len(rows), 200):
        client.from_("eval_items").upsert(rows[start:start + 200], on_conflict="task,item").execute()
    counts = {t: sum(1 for r in rows if r["task"] == t) for t in TASKS}
    blank = sum(1 for r in rows if r["task"] == "extraction" and not r["body"]["text"])
    print(f"Published {counts['relevance']} relevance rows, {counts['matching']} matching rows and "
          f"{counts['extraction']} extraction articles" + (f" ({blank} without their text)" if blank else "") + ".")
    if blank:
        print(f"Paste their text into {Path(folder) / TO_FILL} and publish again.")
    return counts


def returned(folder: str | Path, labels: list[dict], names: dict[str, str]) -> dict[str, dict[str, int]]:
    """One returned sheet per labeller and task, the label column filled in from their labels."""
    folder = Path(folder)
    out_dir = folder / "returned"
    out_dir.mkdir(parents=True, exist_ok=True)
    mine = defaultdict(lambda: defaultdict(dict))         # labeller -> task -> item -> label
    secs = defaultdict(float)
    for r in labels:
        mine[r["labeller"]][r["task"]][r["item"]] = r["label"]
        secs[r["labeller"]] += r.get("seconds") or 0
    used, done = set(), {}
    for who, tasks in mine.items():
        name = re.sub(r"[^\w-]+", "-", names.get(who) or who[:8]).strip("-") or who[:8]
        if name in used:
            name = f"{name}-{who[:4]}"
        used.add(name)
        done[name] = {}
        for task, got in tasks.items():
            df = _rows(folder, task)
            if task == "relevance":
                df["relevant"] = [("TRUE" if got[u]["relevant"] else "FALSE") if u in got else "" for u in df.url]
            elif task == "matching":
                df["same"] = [got[i]["same"] if i in got else "" for i in df.id]
            else:
                verdict, errors, missed = [], [], []
                closing = {u: i for i, u in enumerate(df.article_url)}     # each article's blank last row
                for i, r in enumerate(df.itertuples()):
                    g = got.get(r.article_url) or {}
                    lab = (g.get("names") or {}).get(r.entity) if r.entity.strip() else None
                    verdict.append(lab["verdict"] if lab else "")
                    errors.append(", ".join(lab.get("wrong_fields") or []) if lab else "")
                    missed.append("\n".join(g.get("missed") or []) if g and closing[r.article_url] == i else "")
                df["verdict"], df["field_errors"], df["missed"] = verdict, errors, missed
            with pd.ExcelWriter(out_dir / f"{STEMS[task]}-{name}.xlsx", engine="openpyxl") as writer:
                pd.DataFrame({"how long did this take (minutes)": [round(secs[who] / 60)]}).to_excel(
                    writer, sheet_name="start here", index=False)
                df.to_excel(writer, sheet_name="rows", index=False)
            done[name][task] = len(got)
    return done


def pull(folder: str | Path = "data/eval") -> dict[str, dict[str, int]]:
    """Every label from the page, written out as the returned sheets."""
    from src.export.accounts import is_test
    from src.shared.pagination import fetch_all
    from src.shared.supabase_client import get_client
    client = get_client()
    labels = fetch_all(lambda: client.from_("eval_labels").select("task,item,labeller,label,seconds")
                       .order("task").order("item").order("labeller"), order="")
    users = list(client.auth.admin.list_users())
    testers = {u.id for u in users if is_test(u)}
    names = {u.id: (u.user_metadata or {}).get("name") or (u.email or "").split("@")[0] for u in users}
    done = returned(folder, [r for r in labels if r["labeller"] not in testers], names)
    for name, tasks in done.items():
        print(f"  {name}: " + ", ".join(f"{t} {n}" for t, n in tasks.items()))
    print(f"Wrote the returned sheets to {Path(folder) / 'returned'}/. Score them with: python -m src.eval online results")
    return done


def results(folder: str | Path = "data/eval") -> str:
    """Score the returned sheets against the key, and put the report where the page shows it."""
    from src.eval.score import report
    from src.shared.supabase_client import get_client
    folder = Path(folder)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        report(folder / "returned", folder)
    text = buf.getvalue()
    print(text)
    get_client().from_("eval_results").insert({"report": text}).execute()
    print("The report is on the Evaluation page.")
    return text


def main(argv: list[str]) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="python -m src.eval online")
    parser.add_argument("step", choices=("publish", "pull", "results"))
    parser.add_argument("--folder", default="data/eval", help="where the sheets and their keys are")
    parser.add_argument("--no-fetch", action="store_true", help="publish with the articles' text already kept, fetching none")
    parser.add_argument("--drop-labels", action="store_true",
                        help="publish even when labels sit on rows the new draw drops: they are saved to a file, then taken off")
    args = parser.parse_args(argv)
    if args.step == "publish":
        if publish(args.folder, fetch=not args.no_fetch, drop_labels=args.drop_labels) is None:
            return 1
    elif args.step == "pull":
        pull(args.folder)
    else:
        results(args.folder)
    return 0
