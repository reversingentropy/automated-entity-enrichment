"""
Malay and Tamil in the evaluation: a sample of the Berita Harian and Tamil Murasu archive, put through the
nightly pipeline's own Gemini steps, so that its answers can be labelled like the English and Chinese ones.

The archive (scripts/sea_news.py) has never been through the pipeline, so until this runs there is nothing to
check. Nothing is written to the database. Each answer is kept under data/eval/sea/ the moment it comes back, so
a run stopped by the daily allowance, or by Ctrl+C, carries on where it left off.

    python -m src.eval sea draw                 # the sample: 4,000 Malay and 5,500 Tamil headlines, every year in proportion
    python -m src.eval sea status               # what is done, and the Gemini requests still to go
    python -m src.eval sea run --requests 10    # up to 10 Gemini requests: relevance, then extraction, then resolution

Each step is asked what the pipeline asks, with its prompt, models and settings (config/pipeline.toml):
- relevance: headline and summary, 100 to a request. The archive holds the page's own headline, which is often
  reworded from the printed one the live feed carries. The summary is the article's first sentence; the feed's
  is its first paragraph, and the two are the same about half the time.
- extraction: 100 articles a language, drawn from those relevance kept, each year in proportion, one to a
  request. The text is the one collected with the archive, read the way Job 2 reads a page, so no page is
  fetched again.
- resolution: every name extraction found, with the TTE records the candidate search offers (read from the
  database, never written), one article to a request.

The requests share the free daily allowance with the nightly pipeline, so a run makes only as many as
--requests allows. About 490 in all: 95 for relevance, 200 for extraction, up to 200 for resolution.

The sizes put Malay and Tamil where Chinese is. Gemini kept about 5 Malay headlines in 100 and 4 Tamil on
the live feed, so 4,000 and 5,500 headlines give about 200 kept each: relevance precision within about ±6.
Their articles carry fewer names than English ones (about 1.7), so 100 articles a language give about 165
names, extraction within about ±6.5, and about 60 matched pairs, matching within about ±9.

The sample is drawn from the articles collected, which are not quite the whole archive: each month's sitemap
lists at most 1,000 links, and a page that could not be read is not in it.
"""

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

from src.eval.plan import SEED, allocate

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "data" / "sea_news" / "articles.jsonl"
DIR = ROOT / "data" / "eval" / "sea"
LANGS = {"ms": "Malay", "ta": "Tamil"}
HEADLINES = {"ms": 4000, "ta": 5500}     # for relevance: about 200 kept each
ARTICLES = 100          # per language, from those relevance kept, for extraction and resolution
STEPS = ("relevance", "extraction", "resolution")
SENTENCE_END = re.compile(r"[.!?][”\"’)]*\s")
# What each paper's page adds to its headline, which the feed's headline does not carry.
SITE_SUFFIX = re.compile(r",\s*[^,]*\s-\s(?:Beritaharian\.sg|தமிழ் முரசு [^,]*, Tamil Murasu)\s*$")


class Spent(Exception):
    """This run's requests are used up."""


def first_sentence(text: str, least: int = 40) -> str:
    """The article's opening sentence, at least `least` characters: the nearest the archive has to the feed's summary."""
    for m in SENTENCE_END.finditer(text):
        if m.end() >= least:
            return text[:m.end()].strip()
    return text[:300].strip()


def headline(article: dict) -> str:
    """The headline as the feed gives it: the printed one where the archive has it, else the page's without the paper's name."""
    return re.sub(r"\s+", " ", article.get("listed_title") or SITE_SUFFIX.sub("", article["title"])).strip()


def readable(article: dict) -> bool:
    """Whether Job 2 would take the article's text: as long as its scraper asks."""
    from src.job2_extraction.scraper import minimum_for
    text = article.get("text") or ""
    return bool(article.get("title")) and len(text) >= minimum_for(text)


def by_year(items: list[dict], n: int, rng: random.Random) -> tuple[list[dict], dict]:
    """n items at random, each year given rows in proportion to its size; and per year, [items, drawn]."""
    years: dict[str, list[dict]] = {}
    for x in items:
        years.setdefault(x["year"], []).append(x)
    got = allocate({y: len(xs) for y, xs in sorted(years.items())}, n)
    drawn = []
    for y in sorted(got):
        xs = sorted(years[y], key=lambda x: x["url"])
        rng.shuffle(xs)
        drawn += xs[:got[y]]
    return drawn, {y: [len(years[y]), got.get(y, 0)] for y in sorted(years)}


def draw(archive: Path = ARCHIVE, folder: Path = DIR, sizes: dict = HEADLINES) -> dict:
    """
    The sample, written to dataset.jsonl, and the draw, to draw.json. Drawn once: an existing dataset is kept,
    since answers already given are keyed to its ids.
    """
    data, plan = folder / "dataset.jsonl", folder / "draw.json"
    if data.exists():
        raise SystemExit(f"{data} already exists; its answers are keyed to it. Move the folder away to draw again.")
    seen, pools, unreadable = set(), {lang: [] for lang in LANGS}, {lang: 0 for lang in LANGS}
    with archive.open(encoding="utf-8") as f:
        for line in f:
            a = json.loads(line)
            if a.get("lang") not in LANGS or a["url"] in seen:
                continue
            seen.add(a["url"])
            if not readable(a):
                unreadable[a["lang"]] += 1
                continue
            year = (a.get("published") or a.get("listed_date") or "")[:4] or "unknown"
            pools[a["lang"]].append({**a, "year": year})
    rng = random.Random(SEED)
    rows, groups = [], {}
    for lang, pool in pools.items():
        got, years = by_year(pool, sizes[lang], rng)
        rows += got
        groups[lang] = {"population": len(pool), "unreadable": unreadable[lang], "drawn": len(got), "years": years}
    rng.shuffle(rows)
    folder.mkdir(parents=True, exist_ok=True)
    with data.open("w", encoding="utf-8") as f:
        for i, a in enumerate(rows, start=1):
            f.write(json.dumps({
                "id": i, "url": a["url"], "lang": a["lang"], "year": a["year"],
                "published": a.get("published") or a.get("listed_date"),
                "title": headline(a),
                "description": first_sentence(a["text"]), "text": a["text"],
            }, ensure_ascii=False) + "\n")
    out = {"seed": SEED, "headlines": groups, "extraction": {}}
    plan.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def _load(path: Path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def _save(path: Path, value) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


class Run:
    """The answers so far, and the steps that add to them. The model calls are passed in, so tests need no Gemini."""

    def __init__(self, folder: Path = DIR, requests: int = 10, ask=None, pause=time.sleep):
        self.folder, self.left, self.pause = folder, requests, pause
        self.ask = ask or _gemini()
        self.data = [json.loads(line) for line in (folder / "dataset.jsonl").open(encoding="utf-8")]
        self.plan = _load(folder / "draw.json", {})
        self.answers = {s: _load(folder / f"{s}.json", {}) for s in STEPS}

    def _spend(self) -> None:
        if self.left <= 0:
            raise Spent
        self.left -= 1

    def _keep(self, step: str) -> None:
        _save(self.folder / f"{step}.json", self.answers[step])

    def relevance(self, batch_size: int, gap: float) -> None:
        done = self.answers["relevance"]
        for lang in LANGS:
            todo = [a for a in self.data if a["lang"] == lang and str(a["id"]) not in done]
            for start in range(0, len(todo), batch_size):
                batch = todo[start:start + batch_size]
                self._spend()
                kept, model = self.ask["relevance"](batch)
                for a in batch:
                    done[str(a["id"])] = {"relevant": a["id"] in kept, "reason": kept.get(a["id"]), "model": model}
                self._keep("relevance")
                print(f"  relevance, {LANGS[lang]}: {sum(str(a['id']) in done for a in self.data if a['lang'] == lang)}"
                      f" of {sum(a['lang'] == lang for a in self.data)} headlines answered, {len(kept)} kept in this batch")
                self.pause(gap)

    def chosen(self, lang: str) -> list[int]:
        """The language's extraction articles: drawn once every one of its headlines has an answer, then fixed."""
        fixed = self.plan.setdefault("extraction", {})
        if lang not in fixed:
            mine = [a for a in self.data if a["lang"] == lang]
            if any(str(a["id"]) not in self.answers["relevance"] for a in mine):
                return []
            kept = [a for a in mine if self.answers["relevance"][str(a["id"])]["relevant"]]
            got, years = by_year(kept, ARTICLES, random.Random(f"{SEED}-{lang}"))
            fixed[lang] = {"kept": len(kept), "years": years, "ids": [a["id"] for a in got]}
            _save(self.folder / "draw.json", self.plan)
        return fixed[lang]["ids"]

    def extraction(self, gap: float) -> None:
        done, by_id = self.answers["extraction"], {a["id"]: a for a in self.data}
        for lang in LANGS:
            for i in self.chosen(lang):
                if str(i) in done:
                    continue
                self._spend()
                a = by_id[i]
                entities, model = self.ask["extraction"](a)
                done[str(i)] = {"model": model, "entities": entities}
                self._keep("extraction")
                print(f"  extraction, {LANGS[lang]}: {a['title'][:60]} -> {len(entities)} name(s)")
                self.pause(gap)

    def resolution(self, gap: float) -> None:
        done, by_id = self.answers["resolution"], {a["id"]: a for a in self.data}
        for key, got in self.answers["extraction"].items():
            if key in done or not got["entities"]:
                continue
            self._spend()
            a = by_id[int(key)]
            entities = [{**e, "id": int(key) * 100 + n} for n, e in enumerate(got["entities"])]
            rows, candidates, model = self.ask["resolution"](a, entities)
            done[key] = {"model": model, "entities": entities, "candidates": candidates, "rows": rows}
            self._keep("resolution")
            print(f"  resolution, {LANGS[a['lang']]}: {a['title'][:60]} -> "
                  f"{sum(r['resolution_action'] == 'MATCH_AND_UPDATE' for r in rows)} matched of {len(entities)}")
            self.pause(gap)

    def go(self, settings) -> bool:
        """The steps in order, until done or out of requests. True when everything is answered."""
        try:
            self.relevance(settings.relevance.batch_size, settings.relevance.seconds_between_batches)
            self.extraction(settings.extraction.seconds_between_articles)
            self.resolution(settings.resolution.seconds_between_articles)
        except Spent:
            return False
        return not remaining(self.data, self.plan, self.answers)


def remaining(data: list[dict], plan: dict, answers: dict) -> dict:
    """The requests each step still needs: relevance's exactly; extraction and resolution's at most."""
    rel = sum(1 for lang in LANGS for _ in range(0, sum(
        1 for a in data if a["lang"] == lang and str(a["id"]) not in answers["relevance"]), 100))
    ext = sum(ARTICLES if lang not in plan.get("extraction", {}) else
              sum(str(i) not in answers["extraction"] for i in plan["extraction"][lang]["ids"]) for lang in LANGS)
    res = ext + sum(1 for k, v in answers["extraction"].items() if v["entities"] and k not in answers["resolution"])
    return {s: n for s, n in zip(STEPS, (rel, ext, res)) if n}


def _gemini() -> dict:
    """The pipeline's own steps, without its writes."""
    from src.job1_relevance.prompt import classify
    from src.job2_extraction.prompt import extract
    from src.job2_extraction.update import build_rows as entity_rows
    from src.job3_resolution.candidates import candidates_for
    from src.job3_resolution.prompt import build_entity_block, resolve
    from src.job3_resolution.update import build_rows as match_rows
    from src.shared import gemini_client

    def relevance(batch):
        kept = classify([{"id": a["id"], "title": a["title"], "description": a["description"]} for a in batch])
        return kept, gemini_client.LAST_MODEL

    def extraction(a):
        rows = entity_rows(a["id"], extract(a["title"], a["text"], a["published"]))
        return [{k: v for k, v in r.items() if k != "article_id"} for r in rows], gemini_client.LAST_MODEL

    def resolution(a, entities):
        year = int(a["year"]) if str(a["year"]).isdigit() else None
        candidates = {e["id"]: candidates_for(e, year) for e in entities}
        response = resolve([build_entity_block(e, candidates[e["id"]], a["title"]) for e in entities])
        return match_rows(response, entities, candidates), {str(k): v for k, v in candidates.items()}, gemini_client.LAST_MODEL

    return {"relevance": relevance, "extraction": extraction, "resolution": resolution}


def status(folder: Path = DIR) -> None:
    data = [json.loads(line) for line in (folder / "dataset.jsonl").open(encoding="utf-8")]
    plan = _load(folder / "draw.json", {})
    answers = {s: _load(folder / f"{s}.json", {}) for s in STEPS}
    for lang, name in LANGS.items():
        mine = [a for a in data if a["lang"] == lang]
        rel = [answers["relevance"][str(a["id"])] for a in mine if str(a["id"]) in answers["relevance"]]
        ids = plan.get("extraction", {}).get(lang, {}).get("ids", [])
        ext = [answers["extraction"][str(i)] for i in ids if str(i) in answers["extraction"]]
        res = [answers["resolution"][str(i)] for i in ids if str(i) in answers["resolution"]]
        rows = [r for v in res for r in v["rows"]]
        print(f"{name}: relevance {len(rel)} of {len(mine)} headlines, {sum(r['relevant'] for r in rel)} kept; "
              f"extraction {len(ext)} of {len(ids) or ARTICLES} articles, {sum(len(v['entities']) for v in ext)} names; "
              f"resolution {len(res)} articles, {sum(r['resolution_action'] == 'MATCH_AND_UPDATE' for r in rows)} matched")
    left = remaining(data, plan, answers)
    print("Requests still to go: " + (", ".join(f"{s} {n}" for s, n in left.items()) + " (extraction and resolution"
                                      " at most)" if left else "none; every answer is in."))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.eval sea")
    parser.add_argument("action", choices=("draw", "status", "run"))
    parser.add_argument("--requests", type=int, default=10,
                        help="Gemini requests this run may make; they share the nightly pipeline's daily allowance")
    args = parser.parse_args(argv)
    if args.action == "draw":
        out = draw()
        for lang, g in out["headlines"].items():
            print(f"{LANGS[lang]}: {g['drawn']:,} of {g['population']:,} readable headlines "
                  f"({g['unreadable']:,} with too little text left out), from {min(g['years'])} to {max(g['years'])}")
        print(f"Written to {DIR}/. Next: python -m src.eval sea run --requests 10")
        return 0
    if not (DIR / "dataset.jsonl").exists():
        print("No sample yet: python -m src.eval sea draw")
        return 1
    if args.action == "status":
        status()
        return 0
    from src.shared.config import SETTINGS
    run = Run(requests=args.requests)
    try:
        finished = run.go(SETTINGS)
    except Exception as exc:          # a daily cap, or a model that did not answer: what came back is kept
        print(f"Stopped: {type(exc).__name__}: {str(exc)[:200]}")
        status()
        return 1
    status()
    return 0 if finished or run.left == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
