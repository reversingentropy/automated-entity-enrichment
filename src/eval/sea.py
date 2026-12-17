"""
Malay and Tamil in the evaluation: a sample of the Berita Harian and Tamil Murasu archive, put through the
nightly pipeline's own Gemini steps, so that its answers can be labelled like the English and Chinese ones.

The archive (scripts/sea_news.py) has never been through the pipeline, so until this runs there is nothing to
check. Nothing is written to the database. Each answer is kept under data/eval/sea/ the moment it comes back, so
a run stopped by the daily allowance, or by Ctrl+C, carries on where it left off.

    python -m src.eval sea draw                 # the sample: 4,000 Malay and 5,500 Tamil headlines, every year in proportion
    python -m src.eval sea status               # what is done, and the Gemini requests still to go
    python -m src.eval sea run --requests 10    # up to 10 Gemini requests: relevance, then extraction, then resolution
    python -m src.eval sea csv                  # or the same requests as rows of a CSV, answered by hand
    python -m src.eval sea csv --answers data/eval/sea/<answered>.csv   # read back answers saved as another file

The CSV (data/eval/sea/prompts.csv) holds one row per article still to be asked about: the prompt with its
text in one cell, the task, language, paper and id, the model the answer comes from (filled in as
config/pipeline.toml's first, with "by hand"), and a note. It has no answer column: whatever answers it adds
one, under any name, and that column is read back. The id is the article's, in the
sample; with the task, it says which request a row is. A relevance row is one headline, and
its answer is True or False: the pipeline's own rules, with the output asked for changed from a list of the
relevant ids in a batch of 100 to that one word (relevance_alone). So relevance answered here is asked one
headline at a time, as a run does not; each answer records which (`batch`), and they can be scored apart.
Extraction and matching rows are one article each, as the pipeline asks, and their answer is the model's
JSON. With the answers in their column, run the command again: they are read back and checked as the
pipeline checks Gemini's, kept with those a run gets, and the file is written again with what is still to
ask. A row whose answer fails the check comes back, with the reason in its note. Each step needs the
last one's answers, so the file grows a step at a time: extraction's rows appear once every headline of a
language is answered, matching's once its articles are. The answers are the same either way, so `run` and
`csv` can be mixed. The file before each rewrite is kept as prompts-previous.csv.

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
import csv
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
SOURCES = {"ms": "Berita Harian", "ta": "Tamil Murasu"}
CSV, CSV_KEY = "prompts.csv", "prompts-key.json"
COLUMNS = ["prompt", "task", "language", "source", "id", "model", "note"]
TASK_NAMES = {"relevance": "relevance", "extraction": "extraction", "resolution": "matching"}
EXCEL_CELL = 32_767     # the most Excel shows in a cell; saved from Excel, a longer prompt is cut there
csv.field_size_limit(2**31 - 1)     # a matching prompt, with every name's records, runs past csv's 131,072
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
        self.ask = _gemini() if ask is None else ask
        self.data = [json.loads(line) for line in (folder / "dataset.jsonl").open(encoding="utf-8")]
        self.plan = _load(folder / "draw.json", {})
        self.answers = {s: _load(folder / f"{s}.json", {}) for s in STEPS}

    def _spend(self) -> None:
        if self.left <= 0:
            raise Spent
        self.left -= 1

    def _keep(self, step: str) -> None:
        # Answered requests are never changed, only added: what another run or the CSV kept since this one
        # started is joined in rather than written over.
        path = self.folder / f"{step}.json"
        for k, v in _load(path, {}).items():
            self.answers[step].setdefault(k, v)
        _save(path, self.answers[step])

    def relevance(self, batch_size: int, gap: float) -> None:
        done = self.answers["relevance"]
        for lang in LANGS:
            todo = [a for a in self.data if a["lang"] == lang and str(a["id"]) not in done]
            for start in range(0, len(todo), batch_size):
                batch = todo[start:start + batch_size]
                self._spend()
                kept, model = self.ask["relevance"](batch)
                for a in batch:
                    done[str(a["id"])] = {"relevant": a["id"] in kept, "reason": kept.get(a["id"]), "model": model,
                                          "batch": len(batch)}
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


def relevance_alone(article: dict, rules: str | None = None) -> str:
    """
    The relevance prompt for one headline, answered True or False: prompts/relevance.txt's rules as they are,
    with its output instructions (a JSON list of the relevant ids in a batch) replaced by that one word.
    """
    if rules is None:
        from src.job1_relevance.prompt import load_prompt
        rules = load_prompt()
    if "OUTPUT INSTRUCTIONS:" not in rules:
        raise ValueError("prompts/relevance.txt has no OUTPUT INSTRUCTIONS: section to replace")
    article_json = json.dumps({"title": article["title"], "description": article["description"]},
                              ensure_ascii=False, indent=2)
    return (rules.split("OUTPUT INSTRUCTIONS:")[0].rstrip() + "\n\nOUTPUT INSTRUCTIONS:\n"
            "Answer with one word only: True if this article meets the criteria, False if it does not. "
            "No explanation, no punctuation.\n\nARTICLE TO SCORE:\n" + article_json)


def true_or_false(answer: str) -> bool:
    """A relevance answer read as the one word it should be; anything else is refused."""
    word = answer.strip().strip("`'\".").strip().lower()
    if word in ("true", "false"):
        return word == "true"
    raise ValueError(f"expected True or False, got {answer.strip()[:60]!r}")


def _steps() -> dict:
    """The pipeline's prompts, and its checks on an answer, for requests answered by hand."""
    from src.job2_extraction.prompt import render as extraction_prompt
    from src.job2_extraction.update import build_rows as entity_rows
    from src.job3_resolution.candidates import candidates_for
    from src.job3_resolution.prompt import build_entity_block, render as resolution_prompt
    from src.job3_resolution.update import build_rows as match_rows
    from src.shared.models import ExtractionResponse, ResolutionResponse

    def extraction_result(aid, text):
        rows = entity_rows(aid, ExtractionResponse.model_validate_json(text))
        return [{k: v for k, v in r.items() if k != "article_id"} for r in rows]

    def candidates(a, entities):
        year = int(a["year"]) if str(a["year"]).isdigit() else None
        return {e["id"]: candidates_for(e, year) for e in entities}

    return {
        "relevance_prompt": relevance_alone,
        "extraction_prompt": lambda a: extraction_prompt(a["title"], a["text"], a["published"]),
        "extraction_result": extraction_result,
        "candidates": candidates,
        "resolution_prompt": lambda a, entities, found: resolution_prompt(
            [build_entity_block(e, found[e["id"]], a["title"]) for e in entities]),
        "resolution_result": lambda text, entities, found: match_rows(
            ResolutionResponse.model_validate_json(text), entities, found),
    }


def row_key(row: dict) -> str:
    """What ties a CSV row to its request: its task and the article's id, as "relevance-9499"."""
    return f"{str(row.get('task') or '').strip()}-{str(row.get('id') or '').strip()}"


def answer_in(row: dict) -> str:
    """
    A row's answer: the CSV is written without an answer column, so it is the first column after the CSV's own,
    whatever it was named, or a cell past the last heading, where a tool wrote one without a name. Columns a
    tool adds after its answer, such as a status, are not read.
    """
    for name, value in row.items():
        if name is None:
            return next((v for v in value if (v or "").strip()), "").strip()
        if name not in COLUMNS:
            return (value or "").strip()
    return ""


def json_part(answer: str) -> str:
    """The JSON in an answer copied from a chat window, without a ```json fence or words around it."""
    start, end = answer.find("{"), answer.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the answer")
    return answer[start:end + 1]


class ByHand:
    """The requests a run would make, as CSV rows to answer by hand, and the answers read back into the run's files."""

    def __init__(self, folder: Path = DIR, steps=None, settings=None):
        if settings is None:
            from src.shared.config import SETTINGS as settings
        self.folder, self.settings = folder, settings
        self.steps = steps or _steps()
        self.run = Run(folder, requests=0, ask={})
        self.asked = _load(folder / CSV_KEY, {})

    def _model(self, step: str) -> str:
        return f"{getattr(self.settings, step).models[0]} (by hand)"

    def _row(self, step: str, lang: str, article: int, prompt: str) -> dict:
        note = ("Longer than Excel shows in a cell: answer it without saving the file from Excel."
                if len(prompt) > EXCEL_CELL else "")
        return {"prompt": prompt, "task": TASK_NAMES[step], "language": LANGS[lang],
                "source": SOURCES[lang], "id": article, "model": self._model(step), "note": note}

    def rows(self) -> tuple[list[dict], dict]:
        """Every request that can be made now, and the key that ties each row to what it asks about."""
        r, out, key = self.run, [], {}
        by_id = {a["id"]: a for a in r.data}
        for lang in LANGS:
            for a in r.data:
                if a["lang"] == lang and str(a["id"]) not in r.answers["relevance"]:
                    rid = f"relevance-{a['id']}"
                    key[rid] = {"step": "relevance", "id": a["id"]}
                    out.append(self._row("relevance", lang, a["id"], self.steps["relevance_prompt"](a)))
        for lang in LANGS:
            for i in r.chosen(lang):
                if str(i) not in r.answers["extraction"]:
                    rid = f"extraction-{i}"
                    key[rid] = {"step": "extraction", "id": i}
                    out.append(self._row("extraction", lang, i, self.steps["extraction_prompt"](by_id[i])))
        for k, got in r.answers["extraction"].items():
            if k in r.answers["resolution"] or not got["entities"]:
                continue
            a = by_id[int(k)]
            entities = [{**e, "id": int(k) * 100 + n} for n, e in enumerate(got["entities"])]
            rid = f"matching-{k}"
            # A row already handed out keeps the records found for it, so the prompt, and the answer checked
            # against them, stay as they were when the database has changed since.
            before = self.asked.get(rid)
            if before and before.get("entities") == entities:
                found = {int(e): c for e, c in before["candidates"].items()}
            else:
                found = self.steps["candidates"](a, entities)
            key[rid] = {"step": "resolution", "id": int(k), "entities": entities,
                        "candidates": {str(e): c for e, c in found.items()}}
            out.append(self._row("resolution", a["lang"], int(k), self.steps["resolution_prompt"](a, entities, found)))
        return out, key

    def keep(self, k: dict, answer: str, model: str) -> None:
        """One answer, checked as the pipeline checks Gemini's, kept unless that request is answered already."""
        r = self.run
        if k["step"] == "relevance":
            r.answers["relevance"].setdefault(str(k["id"]), {"relevant": true_or_false(answer), "reason": None,
                                                             "model": model, "batch": 1})
            r._keep("relevance")
            return
        text = json_part(answer)
        if k["step"] == "extraction":
            entities = self.steps["extraction_result"](k["id"], text)
            r.answers["extraction"].setdefault(str(k["id"]), {"model": model, "entities": entities})
        else:
            found = {int(e): c for e, c in k["candidates"].items()}
            rows = self.steps["resolution_result"](text, k["entities"], found)
            r.answers["resolution"].setdefault(str(k["id"]), {"model": model, "entities": k["entities"],
                                                              "candidates": k["candidates"], "rows": rows})
        r._keep(k["step"])

    def read(self, path: Path) -> tuple[int, dict]:
        """The answers filled in on the CSV: how many were kept, and the problem with each that was not."""
        key = _load(self.folder / CSV_KEY, {})
        kept, problems = 0, {}
        try:
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
        except UnicodeDecodeError:
            raise SystemExit(f"{path} is not UTF-8: save it as 'CSV UTF-8', or the Malay and Tamil text is lost.")
        for row in rows:
            answer, rid = answer_in(row), row_key(row)
            if not answer:
                continue
            if rid not in key:
                problems[rid] = "Not a row of the last CSV made."
                continue
            try:
                self.keep(key[rid], answer, (row.get("model") or "").strip() or "unknown (by hand)")
                kept += 1
            except Exception as exc:
                problems[rid] = f"Answer not taken, {type(exc).__name__}: {' '.join(str(exc).split())[:300]}"
        return kept, problems


def by_hand(folder: Path = DIR, steps=None, settings=None, answers: Path | None = None) -> dict:
    """
    Read back the answers on the CSV, or on `answers`, the CSV as a tool saved it under another name; then write
    the CSV again with every request still to make.
    """
    hand, path = ByHand(folder, steps, settings), folder / CSV
    if answers is not None and not answers.exists():
        raise SystemExit(f"{answers} not found")
    source = answers or path
    kept, problems = hand.read(source) if source.exists() else (0, {})
    rows, key = hand.rows()
    for row in rows:
        row["note"] = problems.get(row_key(row), row["note"])
    if path.exists():
        path.replace(folder / "prompts-previous.csv")
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.DictWriter(f, fieldnames=COLUMNS)
        out.writeheader()
        out.writerows(rows)
    tmp.replace(path)
    _save(folder / CSV_KEY, key)
    counts = {}
    for row in rows:
        counts[row["task"]] = counts.get(row["task"], 0) + 1
    return {"kept": kept, "problems": problems, "rows": counts}


# Their rows on the labelled sheets (src/eval/sheets.py). Every headline Gemini kept is labelled, and 500 of
# those it dropped; every article drawn for extraction; and every pair its matching said yes or no to. A row's
# weight is how many items of the archive it stands for: the sample's own weight within the 4,000 or 5,500,
# times how many collected headlines of its year each of those stands for.
DROPPED = 500
MATCH_ID = 1_000_000_000        # a pair's row id, above any candidate_matches id: MATCH_ID + the name's id


class Sheets:
    """Malay and Tamil rows for the labelled sheets, from the answers kept here, once every one is in."""

    def __init__(self, folder: Path = DIR):
        self.folder = folder
        data = [json.loads(line) for line in (folder / "dataset.jsonl").open(encoding="utf-8")] \
            if (folder / "dataset.jsonl").exists() else []
        self.data = {a["id"]: a for a in data}
        self.plan = _load(folder / "draw.json", {})
        self.answers = {s: _load(folder / f"{s}.json", {}) for s in STEPS}
        self.ready = bool(data) and not remaining(data, self.plan, self.answers)

    def scale(self, a: dict) -> float:
        """How many collected headlines of its language and year one sampled headline stands for."""
        pop, drawn = self.plan["headlines"][a["lang"]]["years"][a["year"]]
        return pop / drawn

    def article_weight(self, a: dict) -> float:
        """How many articles of the archive one drawn for extraction stands for."""
        kept, drawn = self.plan["extraction"][a["lang"]]["years"][a["year"]]
        return kept / drawn * self.scale(a)

    def relevance(self, rng: random.Random, by_year) -> tuple[list[tuple[dict, dict]], dict]:
        """(sheet row, key row) for every headline drawn, and the groups for 0-plan.json."""
        out, groups = [], {}
        for lang, name in LANGS.items():
            mine = sorted((a for a in self.data.values() if a["lang"] == lang), key=lambda a: a["id"])
            said = {a["id"]: self.answers["relevance"][str(a["id"])] for a in mine}
            kept = [(a, 1.0) for a in mine if said[a["id"]]["relevant"]]
            rest = [a for a in mine if not said[a["id"]]["relevant"]]
            dropped, years, _ = by_year(rest, lambda a: a["year"], DROPPED, rng)
            for side, got, label in (("kept", kept, f"the app called it relevant, {name}"),
                                     ("dropped", dropped, f"the app rejected it, {name}")):
                for a, w in got:
                    out.append(({"url": a["url"], "source": SOURCES[lang], "published": (a["published"] or "")[:10],
                                 "title": a["title"], "description": a["description"], "relevant": ""},
                                {"url": a["url"], "app_said": side == "kept", "stratum": label,
                                 "weight": round(w * self.scale(a), 3), "year": a["year"], "language": lang,
                                 "asked_with": said[a["id"]].get("batch") or 100}))
                pool = [a for a, _ in kept] if side == "kept" else rest
                groups[f"{side}-{lang}"] = {
                    "label": label, "population": round(sum(self.scale(a) for a in pool)), "drawn": len(got),
                    "years": ({y: [sum(a["year"] == y for a in pool)] * 2 for y in sorted({a["year"] for a in pool})}
                              if side == "kept" else years)}
        return out, groups

    def extraction(self) -> tuple[list[dict], dict[str, str], dict]:
        """The drawn articles, each with its names, its weight and its text; and the groups for 0-plan.json."""
        out, texts, groups = [], {}, {}
        for lang, name in LANGS.items():
            fixed = self.plan["extraction"][lang]
            for i in fixed["ids"]:
                a = self.data[i]
                entities = self.answers["extraction"][str(i)]["entities"]
                out.append({"article": a, "lang": lang, "weight": self.article_weight(a),
                            "names": [{**e, "id": i * 100 + n} for n, e in enumerate(entities)]})
                texts[a["url"]] = a["text"]
            kept = [a for a in self.data.values() if a["lang"] == lang
                    and self.answers["relevance"][str(a["id"])]["relevant"]]
            groups[lang] = {"label": f"{name} articles", "population": round(sum(self.scale(a) for a in kept)),
                            "drawn": len(fixed["ids"]), "years": fixed["years"]}
        return out, texts, groups

    def matching(self, plausible) -> list[dict]:
        """
        Every pair the model said yes or no to, as sheets.matching draws them: yes, the record it matched; no,
        the best record it was shown and did not take.
        """
        out = []
        for k, got in sorted(self.answers["resolution"].items(), key=lambda x: int(x[0])):
            a = self.data[int(k)]
            names = {e["id"]: e for e in got["entities"]}
            for r in got["rows"]:
                eid = int(r["extracted_id"])
                shown = r.get("candidates") or got["candidates"].get(str(eid)) or []
                if r["resolution_action"] == "MATCH_AND_UPDATE" and r.get("matched_uid"):
                    side, uid = "matched", str(r["matched_uid"])
                elif r["resolution_action"] == "CREATE_NEW" and plausible(shown):
                    side, uid = "rejected", str(plausible(shown)[0]["canonical_uid"])
                else:
                    continue
                out.append({"id": MATCH_ID + eid, "entity": names[eid], "article": a, "lang": a["lang"],
                            "side": side, "uid": uid, "weight": self.article_weight(a)})
        return out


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
    parser.add_argument("action", choices=("draw", "status", "run", "csv"))
    parser.add_argument("--answers", type=Path, help="csv: the answered CSV, if saved under another name")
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
    if args.action == "csv":
        got = by_hand(answers=args.answers)
        if got["kept"] or got["problems"]:
            print(f"Answers read back: {got['kept']} kept, {len(got['problems'])} not taken.")
            for rid, why in got["problems"].items():
                print(f"  {rid}: {why}")
        print(f"{DIR / CSV}: " + (", ".join(f"{n} {task}" for task, n in got["rows"].items()) + " row(s) to answer"
                                   if got["rows"] else "nothing left to ask."))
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
