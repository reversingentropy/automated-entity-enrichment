# Automated Entity Enrichment

A scheduled pipeline that reads Singapore news articles, decides which ones
imply a change to a knowledge base record, extracts the entities involved, and
resolves them against the TTE authority file. What it proposes goes to a
librarian, one card at a time, and nothing is written to the authority file
by a machine.

Built around Supabase (Postgres) and Gemini, running on GitHub Actions. The
historical archive runs the same code through an institutional model.

## How it works

```
RSS feeds ──> article   (Job 0, src/job0_ingest: every two hours, reading the
                         feed list from the rss_feeds table; a story already
                         stored at another address is kept as a judged copy)
                  │
   ┌──────────────┴───────────────────┐
   │ 1  RELEVANCE            00:00 SGT│  queue: relevant IS NULL
   │    one batched call, title+desc  │  writes: relevant, reason
   └──────────────┬───────────────────┘
                  │ relevant = true
   ┌──────────────┴───────────────────┐
   │ 2  EXTRACTION            after 1 │  queue: NOT processed_extraction
   │    fetch, extract, keep entities │  writes: extracted_entities
   └──────────────┬───────────────────┘
                  │
   ┌──────────────┴───────────────────┐    ┌──────────────────────────┐
   │ 3  RESOLUTION            after 2 │◄───│ TTE LOADER    nightly    │
   │    trigram + canonical_uid       │    │ new CSVs in the bucket   │
   │    per article, sparse output    │    │ upsert by Key UID        │
   └──────────────┬───────────────────┘    │ replaces the last dump   │
                  │ candidate_matches      └────────────┬─────────────┘
                  │                                     ▼
   ┌──────────────┴───────────────────┐            entities
   │ 4  CARDS          src/export     │  one card per record, article order,
   └──────────────┬───────────────────┘  subject first; one note per field
                  │
   ┌──────────────┴───────────────────┐
   │ 5  REVIEW           the desk     │  a person: same record? then each change;
   └──────────────┬───────────────────┘  online, the database deals one record at a time
                  │
   ┌──────────────┴───────────────────┐
   │ 6  SHEETS            two CSVs    │  every decision; approved changes for
   └──────────────────────────────────┘  a cataloguer, plus non-English names
```

Job 0 runs every two hours on its own. Stages 1-3 and the loader run once a
night, and so does the deck publish for stage 5. Stage 4 is
`src/export/cards.py`; stage 5 is the review desk, served by Cloudflare with
the database behind it ([docs/online.md](docs/online.md), and
[docs/load-balancing.md](docs/load-balancing.md) for how records are shared
out); stage 6 is what the desk hands back, and nothing applies it. Ordering between the jobs is a convenience, not
a requirement: each stage's queue is a column, so a job run out of order
simply finds no work.

This diagram is the pipeline's shape, not the system's. It leaves out
GitHub Actions' scheduling and secrets, the desk's accounts and RLS, the
storage buckets, and what's actually guaranteed under concurrent reviewers.
[docs/architecture.md](docs/architecture.md) has the rest: components,
the full data model, an end-to-end state machine, a contract per stage
(reads/writes/idempotency), the trust boundaries, and what's still not
enforced. Read that first if you're meeting this system cold.

## Layout

```
src/
  shared/           the Supabase and Gemini clients, response schemas, paged
                    reads, the TTE field rules and field-name corrections
  job0_ingest/      the feeds into article, a story already stored kept as a copy
  job1_relevance/   fetch -> prompt -> update
  job2_extraction/  fetch -> scraper -> prompt -> update
  job3_resolution/  fetch -> candidates -> rank -> prompt -> update
                    requeue: what a TTE update invalidates
  manual/           the four model stages by hand in AI Studio: one prompt out, one answer in
  load_tte/         the authority file from the Storage bucket into entities
  export/           cards (the review data), desk_template.html (the first
                    desk, still the zip's), package (a zip for reviewers),
                    proposals (CSV), reviews (collect decisions), site (the
                    online page), weekly (the reviewers' Excel file),
                    notify (the daily email)
  eval/             the resolution prompt against frozen cases (cases.json);
                    the evaluation's sheets, scoring and Evaluation page
  backfill/         the outlets' archives: collect, split, bodies, prompts
                    for an internal model, ingest and resolve by CSV
prototype/          desk.template.html: the second desk, the one online
config/             pipeline.toml: models, thinking, batching and pacing
prompts/            relevance, extraction, resolution, desk_greeting; tte/ holds what the
                    code injects into them or enforces after
sql/                numbered setup scripts, run in order
tests/              unit tests, no network; the desk in headless Chrome, the
                    queue in a throwaway Postgres (Docker)
docs/               how-it-works.md, design.md, architecture.md, online.md,
                    review.md, evaluation*.md, backfill.md, gotchas.md,
                    numbers.md, merging-values.md, descriptions.md and the
                    explainer page
data/               ignored: the archive, the model's answers, built packages
.github/workflows/  one workflow per job, plus tests
```

## Setup

### Install

```bash
uv sync
```

`pyproject.toml` says what the project depends on and `uv.lock` pins the
versions; CI installs with `uv sync --frozen`, which fails if the two drift.

```bash
uv run pytest
```

Every test runs offline against fixtures: no network, no credentials, no
Gemini calls. The desk's tests drive the page in Chrome's headless shell
(`uvx playwright install --only-shell chromium`), and the queue's run the
desk's SQL in a throwaway Postgres in Docker; each is skipped when its tool is
missing. Integration behaviour is checked by running a job with `--dry-run`
and `--limit`.

### Environment

Copy `.env.example` to `.env` and fill in. `.env` is gitignored.

| Variable | Where | Notes |
|---|---|---|
| `SUPABASE_URL` | `.env` + GitHub secret | project URL |
| `SUPABASE_KEY` | `.env` + GitHub secret | **the `sb_secret_` key**: full access, used by the jobs and exports, never put in a page |
| `GEMINI_API_KEY` | `.env` + GitHub secret | from aistudio.google.com/apikey |
| `SUPABASE_ANON_KEY` | `.env` only | the public key; read only when building the online desk's page (`--site`) |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | GitHub secrets only | the reviewers' daily email (`--notify`); without them the run prints the emails in its log ([docs/online.md](docs/online.md#the-daily-email)) |
| `SEALION_API_KEY` | `.env` only | only for `scripts/sealion_trial.py`, the Malay and Tamil trial; nothing live reads it |

Everything that changes what the pipeline does (which model answers each
job, how hard it thinks, how work is batched and paced) is in one file,
`config/pipeline.toml`. Nothing in `.env` or GitHub overrides it, and it is
checked when a job starts, so a misspelt setting stops the run. Changing a
setting is a commit, so the history says which settings produced which
night's results.

### GitHub Actions

Secrets live in the `automated-tte-enrichment` **Environment**, so every
workflow declares `environment: automated-tte-enrichment`; without that line
`secrets.*` are empty strings. The environment needs no variables. Actions
does not read `.env`. Scheduled workflows fire from the
default branch only, hours late under load, and are disabled after 60 days of
inactivity. So the jobs run one after another in a single workflow,
`nightly.yml`, at midnight and noon Singapore time: on separate clocks, a late Job 2
overlapped Job 3 and a night's entities waited a day. Job 0 is the exception:
`job0_ingest.yml` collects articles every two hours, because a feed lists only
its newest 20 to 50 items and twice a day missed what came out in between. Each
single-job workflow remains, to run by hand, and the pipeline's share one
queue so nothing runs alongside anything else.

### Database

Enable `pg_trgm` (Database, Extensions), then run `sql/` in order in the SQL
editor: `01` to `05` create the tables, the retrieval function and the
resolution queue; `06` to `10` are the later migrations (body fetch,
recorded CREATE_NEW, the dropped claim function, the backfill flag, the
article subject); `11` is the online desk (row level security everywhere,
the deck, reviews and claims tables, the bucket); `12` is
the field test (which model answered); `13` the
desk's record lookup; `14` duplicate articles; `15` the desk's queue (holds
that lapse after an hour, decisions saved only through `decide`); `16` its
four groups; `17` closes the article table to the page's key; `18` adds
Berita Harian and Tamil Murasu to the feeds; `19` the evaluation's labelling
page; `20` lets people make their own account, which waits for an admin's
approval (docs/online.md); `21` drops what never held anything (the old
request form's table, the two log tables, three empty columns). Each ends
with an explicit `grant ... to service_role`, which Supabase does not always
do for you.

## Running it

```bash
python -m src.job0_ingest      [--dry-run]              # new feed items into article, unscored
python -m src.job1_relevance  [--limit N] [--dry-run]   # verdict per unscored article
python -m src.job2_extraction [--limit N] [--dry-run]   # entities per relevant article
python -m src.job3_resolution [--limit N] [--dry-run]   # proposals per article's entities
python -m src.job3_resolution --requeue-stale [--dry-run]   # after a TTE import
python -m src.combine         [--limit N] [--dry-run]   # one description addition per record from all its articles
python -m src.combine --recheck [--dry-run]             # the checks again on every stored addition, no model call
python -m src.manual relevance|extraction|matching|combine export|import   # a stage by hand in AI Studio
python -m src.load_tte [--source local] [--dry-run]     # the authority file, from the bucket
python -m src.eval [--case edge-] [--show]              # the resolution prompt on frozen cases
python -m src.eval sheets                               # the evaluation's sheets, drawn from every year (src/eval/plan.py)
python -m src.eval check                                # the scoring tried on made-up data with known answers
python -m src.eval online publish                       # the evaluation's sheets to the desk's Evaluation page, replacing the last draw
python -m src.eval online pull                          # their labels back as returned sheets; `online results` scores them
python -m src.export --package data/dist/tte-desk.zip   # the review desk, as a file
python -m src.export --publish                          # the deck to the database, nightly
python -m src.export --site data/dist/site              # the online desk's page, served locally
python -m src.export --mark-evaluator EMAIL             # give an account the Evaluation page
python -m src.export --reviews data/reviews/            # collect what they decided (or --reviews table)
python -m src.export --weekly                           # the week's approved changes, as the reviewers' Excel file
python -m src.export --notify [--print-only]            # the daily email, only to reviewers with something to do
python -m src.export                                    # proposals as a CSV
python -m src.backfill collect all                      # the archives, see docs/backfill.md
```

Every job follows one rule: **the queue is a column, and nothing is marked
done until the write succeeds.** A failed run leaves rows queued for the next.

When the Gemini API is too busy or out of requests, a stage can be done by
hand in AI Studio. `export` puts everything waiting into one prompt on the
clipboard; paste it into a chat, copy the whole answer back, and `import`
checks it as the API's answer is checked and writes it as the job would,
recording the model as answered by hand. Anything the nightly run did in
between is left alone. The details are at the top of
[`src/manual/__main__.py`](src/manual/__main__.py).

## Where to read more

- [docs/how-it-works.md](docs/how-it-works.md): start here -- the whole journey from the news to the desk, with every value, field and rule, and where each rule lives
- [docs/architecture.md](docs/architecture.md): the system's shape -- components, data model, state machine, stage contracts, trust boundaries, known gaps
- [docs/design.md](docs/design.md): what each stage does and the measurements behind each decision
- [docs/review.md](docs/review.md): the cards, the desk, sending it out, what comes back
- [docs/online.md](docs/online.md): the desk with the database behind it: accounts, one reviewer per card, collecting
- [docs/evaluation.md](docs/evaluation.md): the evaluation plan: accuracy, satisfaction, reliability, and efficiency still to discuss; with the Evaluation page's text
- [docs/backfill.md](docs/backfill.md): the archives and the internal model, with what the round trips returned
- [docs/gotchas.md](docs/gotchas.md): what cost an evening
- [docs/pipeline.html](docs/pipeline.html): the explainer for someone who has never seen any of this
- [docs/load-balancing.md](docs/load-balancing.md): how the desk shares records out, for the team
- [docs/new-record-duplicates.md](docs/new-record-duplicates.md): the same new record created twice: what happens, the fix, for and against, for the team to decide
- [docs/numbers.md](docs/numbers.md): the funnel's figures, dated
- [docs/merging-values.md](docs/merging-values.md): how the cards once hid values and credited the wrong articles, and the fix (built); what the model leaves out, and a prompt rewording tried and dropped
- [docs/descriptions.md](docs/descriptions.md): one description addition from many articles: the plan, with its trial, for discussion

## Where it stands

Figures as of 26 October 2026; [docs/numbers.md](docs/numbers.md) has the full
funnel, regenerated with `python -m src.export --numbers`.

| Stage | State |
|---|---|
| 1. Relevance | nightly (midnight and noon SGT; articles collected every two hours from five outlets, about 120 a day); 324 of 7,173 live articles relevant |
| 2. Extraction | nightly; 650 entities from the live articles |
| 3. Resolution | nightly; all 650 resolved (205 matched, 143 of them with a change; 441 new; 2 unsure) |
| TTE loader | first step of each run, for any new dump uploaded; 52,437 records from TTE-DELTA_20260901 |
| 4. Consolidation | merged into the card layer; not a pipeline stage yet |
| 5. Review | the desk online (accounts made on the page and approved; the database deals one record at a time, and a hold lapses after an hour) and as a zip; 351 cards (242 new entities), none decided for real yet; two trial rounds on the offline desk (14 and 38 records) |
| 6. Export | `--weekly`: the week's approved changes as the reviewers' Excel file; no automatic apply, by design |
| Archive | 295,279 articles (2015 on), 27,941 relevant, 12,447 through extraction (48,387 entities), all answered by the internal model. The answers are kept in files; the articles and entities are still in the database, about 100 MB, until moved out. `python -m src.backfill proposals` writes the unreviewed spreadsheet |

Since late September: five cataloguers tried both desks and chose the
second, which is now the online desk, served by Cloudflare Workers; three
rounds of their feedback are in it (the third on 21 October). Berita Harian
and Tamil Murasu joined the feeds on 18 October, with a SEA-LION trial for
them that replaces nothing live. The evaluation's labelling has its own page
on the desk. The online desk shares records out through the database
([docs/load-balancing.md](docs/load-balancing.md)) and has not yet been used
for real. Most failed nights are Gemini's "high demand" (503), not the daily
allowance.

Known and unfinished:

- Two evaluation cases fail: `edge-homonym-same-profession` matches two
  namesakes who share a profession, and `edge-unnamed-role` matches "the
  Health Minister" to a person.
- Extraction has no evaluation set, so every Job 2 prompt change is unvalidated,
  and given the run-to-run variance above, validating one needs repeated runs.
- Two policy questions are open: what to do when an article contradicts the
  authority record (a different birth year), and how to express an
  organisation rename, since `Successor`/`Predecessor` are not TTE fields.
