# Evaluation

The one plan for evaluating the system: what is measured, how, by whom,
and when. The last part, **On the Evaluation page**, is the text the desk's
Evaluation page shows, word for word: the site build reads it from here.

| Part | The question | How | The team's time | Status |
|---|---|---|---|---|
| 1. Accuracy | Is each AI step right: relevance, extraction, matching? | Three labelled sheets, on the Evaluation page | About 6 hours each for two people, once | Built |
| 2. Satisfaction | Is it good to use? | The standard ten-statement usability survey | 2 minutes, twice | Statements written |
| 3. Reliability | Does it just run? | The nightly run history | None | Nothing to build |
| 4. Efficiency | Is it faster than reading the news by hand? | To discuss with the team | | Not decided |

Effectiveness (how much of the team's own news-driven work the AI finds)
is not measured; the reason is under **Not measured**.

## 1. Accuracy: is each step right?

The AI does three things, and each gets a sheet:

- **Relevance:** 1,400 headlines, 700 in each language. Is each one worth a
  look for TTE? Yes or No, from the headline and summary alone, as the AI
  judges it.
- **Extraction:** 100 articles. For each name the AI found: OK, Wrong, or
  Not worth a record; any wrong detail tapped; and any name it missed added.
- **Matching:** 300 pairs, 150 with Latin names and 150 with Chinese. Is
  the one in the news the same as the TTE record? Same, Different, or
  Can't tell.

### How the rows are drawn

From everything the AI has handled, 2015 to now, in English and Chinese.
Every item sits in one group, and each group is drawn at random, each year
given rows in proportion to its size. Nothing is chosen by hand. Each
language (for matching, each script of the name) is drawn on its own, the
same number of rows each, so Chinese can be scored as surely as English.

| Sheet | Group, in each language | Drawn in each |
|---|---|---:|
| Relevance | the AI kept it | 200 |
| | the AI dropped it, and it names a TTE record | 200 |
| | the AI dropped it, and it names none | 300 |
| Matching | the AI matched it | 75 |
| | the AI turned down the best record it was shown | 75 |
| Extraction | articles the AI found names in | 50 |

How many items each group holds, and so what each row stands for, is
counted at the draw and written in `data/eval/0-sampling.md`. The draw of
22 October 2026, before the split by language, counted 27,941 kept
headlines, 91,182 dropped ones naming a TTE record and 176,146 others;
2,831 matched pairs and 643 turned down; 9,818 English and 2,875 Chinese
articles with names.

The AI's misses are rare and hide where a TTE name appears, so dropped
headlines naming a TTE record are drawn harder. "Names" is mechanical: the
title or summary holds an active TTE record's name in its own language, of
seven characters or more in English and three or more in Chinese. A name
found in more than 1 headline in 100 of its language ("Singapore", 新加坡)
is left out, as too common to point to anything. Each row's weight puts
its group back in proportion when the scores are added up, and the total
counts each language by its size. An extraction
article whose page will not load is passed over for the next one drawn from
its year. The draw writes all of this down, with the random seed, in
`data/eval/0-sampling.md` before anyone labels.

### The rules

- Labellers never see the AI's answer for relevance or matching. The
  answers stay in key files on the PC that scores.
- The rules are the AI's own instructions in plain words (**On the
  Evaluation page**, below), each recording the version of the prompt it
  was written from. When a prompt changes, the tests stop until the rules
  have been checked against it.
- Everyone labels the same first rows: 50 headlines, 50 pairs and 20
  articles. Agreement between labellers (Cohen's kappa) is measured on
  them, so it needs two labellers at least. Below 0.6, that sheet's rules
  are tightened and its shared rows labelled again. A row two people split
  on is settled between them, or by a third, and the agreed answer counts.
- The rest are dealt out by the database, one person each, held for an
  hour. Only accounts marked as evaluators see the page.
- Labels are frozen before scoring. Nothing is relabelled after seeing a
  score.
- The labels are a fixed test set. They judge the item, not the AI's
  answer, so when the model or a prompt changes, the new version is run on
  the same rows and scored again; only names a new extraction finds need
  labelling.

### What comes out

For each step: precision, recall and F1, each with its 95% range, by
language. Matching also by Latin and Chinese names, with the share marked
Can't tell. Extraction also with the wrong details per field, and the
share marked Not worth a record, which counts as right: extraction is not
asked to judge that.

How sure, in each language: about ±5.5 points on relevance precision, ±7
on matching precision, ±6 to 9 on extraction (English to Chinese). Both languages together:
about ±4, ±5 and ±6. Recall rests on rare misses, so its range is wider
(about ±8 on relevance in each language, ±7 together). Drawn 2,000 times
from made-up populations with known answers, each score was within 0.3
points of the truth on average, and its range held the truth 94 to 96
times in 100 (`python -m src.eval check`, run with the tests on every
push). The split between the languages in those populations is a guess
until the next draw counts it.

Alongside, the Evaluation page shows, from the desk's own decisions, the
share of suggested changes reviewers accepted, by field, language and week.

### Time

About 11 hours in all, counting the shared rows twice: roughly 3¼ hours on
relevance (about 8 seconds a row), 2 on matching (about 20 seconds), 6 on
extraction (about 3 minutes an article). Five and a half hours each for two
labellers.

### What it cannot tell you

- Nearly every row comes from the archive's one-off run, not the nightly
  pipeline, which adds about 1 in 100; scoring the nightly pipeline means
  running it on the same rows.
- Articles where the AI found no names are not on the extraction sheet, so
  extraction recall may read a little high.
- Which prompt made each older answer was not recorded.
- Malay and Tamil are not in it; they get a round of their own.

## 2. Satisfaction: is it good to use?

At month one and month three, everyone using the desk completes the
standard usability survey (SUS) on Form.gov.sg: ten statements, each scored
1 (strongly disagree) to 5 (strongly agree). Two minutes.
`python -m src.eval sheets --only sus` writes the statements. The form asks
which round it is (month 1 or month 3) and no names. It reaches the team as
a line on the desk's home screen, shown only while switched on
(`python -m src.export --survey LINK`, then `--survey off`).

Scoring: odd statements score the answer minus 1, even ones 5 minus the
answer; the ten added and multiplied by 2.5 give a score out of 100. About
68 is average; above 80 is good. Read beside what the desk records: how
often a suggestion was edited before it was accepted, how often a record
was kept for review, how often a reviewer searched for a record the AI
should have offered, and the notes left on cards.

## 3. Reliability: does it just run?

From the run history of the **Nightly** workflow on GitHub: nights it ran,
nights it failed and at which step (relevance, extraction, resolution,
publishing, loading a new TTE export). Nobody logs anything.

```bash
gh run list --workflow nightly.yml --limit 100
```

## 4. Efficiency: to discuss with the team

Not decided. The question: is the desk faster than reading the news by
hand? The desk already times every decision; the open question is how to
get the by-hand figure.

- **Option A, a parallel run with a swap.** Two months. Month one, half the
  team uses the desk and half works by hand; month two they swap, so each
  person is compared with themselves (with two on each side and no swap,
  the result would mostly show who is faster). Everyone writes down two
  numbers a week: hours on news-driven TTE work, and changes made. In a
  by-hand month, nobody opens the desk. Out comes minutes per change, desk
  against by hand, per person. Too few people and weeks for a statistical
  test, but a large difference will show. The risk: the weekly numbers get
  forgotten (the desk's weekly boxes were removed for that reason).
- **Option B, one question in the survey.** "Before the desk, how many
  hours a week did you spend reading news for TTE, and how many changes
  came of it?" Rougher, and costs nothing.

To settle: which option; if A, who is on which side, for how long, and
where the weekly numbers go.

## Not measured: effectiveness

How much of the team's own news-driven work the AI finds. The TTE dumps
answer most of it already, and measuring it again during use would cost
three months of everyone logging every change for numbers too small to
read.

Comparing seven TTE dumps from September 2024 to August 2026, only **12%
of the team's record changes involve a name our three news sources
printed** in that period or the two months before; correcting for names in
an article's body but not its headline (1.6 times, measured where full
text was extracted) puts it near **19%**. The rest is cataloguing work. So
two people reading the news by hand make perhaps 20 to 30 news-driven
changes a quarter, and a recall measured on 25 changes carries a margin of
about ±19 points. Of the 280 additions whose name the news printed, the archive run
had found 82 (29%; 65% for deaths), a floor while about 15,500 relevant
articles are still unextracted (`scripts/news_reach.py`).

## When

| When | What |
|---|---|
| Week 1 | Label the three sheets |
| Month 1 | First survey; read the desk's numbers |
| Month 3 | Second survey; the one-page result |

Efficiency fits in once it is decided.

## What comes out

One page that fills in: *relevance, extraction and matching are X, Y and Z%
right; reviewers accept N% of what the desk suggests; users score it S out
of 100; it ran on M of P nights.*

## Commands

```bash
python -m src.eval sheets                       # draw the three sheets (fetches the extraction pages, 10 s apart, about 20 minutes)
python -m src.eval online publish --no-fetch    # put them on the Evaluation page, in place of any earlier draw
python -m src.export --mark-evaluator EMAIL     # let someone label (they sign out and in again)
python -m src.eval online pull                  # the labels back
python -m src.eval online results               # score them, and show the report on the page
python -m src.eval check                        # the scoring tried on made-up data with known answers
```

Publishing a new draw takes the earlier draw's rows off the page, so the two
never mix. If anyone has labelled a row being taken off, it stops and
changes nothing; `--drop-labels` saves those labels to a file in
`data/eval/` and goes ahead.

Before the first publish, `sql/19_evaluation.sql` is run in Supabase. The
sizes and the maths are in `src/eval/plan.py`, the drawing in
`src/eval/sheets.py`, the scoring in `src/eval/score.py`.

## Status

Built: the three sheets and their scoring, the check, the Evaluation page
with its rules and **How this works**, the desk's timing and acceptance
figures, and the survey's statements. Not built: a single command for the
one-page result, and whatever efficiency needs once it is decided.

## On the Evaluation page

Each section below is one piece of the page: **How this works** and its
maths, then each sheet's rules, shown before its rows and a click away on
every row. Each sheet's rules are written from the prompt the AI runs on,
so a labeller checks the AI by the rules it was given, and record the
version of the prompts they were written from; when a prompt changes, the
tests stop until the section has been checked against it
(`tests/test_eval_online.py`).

## How the evaluation works {#how}

We check the AI's three steps against people. Its answers are on file for
everything it has handled since 2015; a fair sample of them is drawn, and
you label it.

- **Relevance:** 1,400 headlines. Is each one worth a look for TTE?
- **Extraction:** 100 articles. Did the AI find the right names, and miss
  any?
- **Matching:** 300 pairs. Is the one in the news the same as the TTE
  record?

Rows come from every year, each year in proportion to its size. English
and Chinese only, each drawn on its own and in equal numbers, so each can
be scored on its own: Malay and Tamil get a round of their own.

For relevance and matching you never see the AI's answer. Your labels are
compared with its answers on the PC that holds them, and only the scores
come back here.

Everyone labels the same first rows: 50 headlines, 50 pairs and 20
articles. That shows how far labellers agree. The rest are dealt out, one
person each.

## The maths, and how we checked it {#maths}

### How sure a score is

A share counted on *n* random rows is within this margin of the truth 95
times in 100: `margin = 1.96 × √(p × (1 − p) ÷ n)`, where *p* is the share.

- 200 headlines the AI kept in one language, 80% right: ±5.5 points
- 75 pairs it matched with names in one script, 90% right: ±6.8 points
- 50 articles in one language: about ±6 points in English and ±9 in
  Chinese, since the names in one article are right or wrong together

Both languages together are surer: about ±4, ±5 and ±6.

How many items there are does not come into it: 200 rows give ±5.5
whether there are 3,000 headlines or 300,000.

### Why these sizes

Run the formula backwards: `rows = 1.96² × p × (1 − p) ÷ margin²`. To be
within 5 points of a share near 80%, it takes about 250 rows; within 3
points, about 680. The margin shrinks with the square root of the rows, so
halving it takes four times the rows. Whatever the AI scores, 200 rows are
never worse than ±7: the worst case is a share of 50%.

The sizes put most margins near ±5 for about 11 hours of labelling in all.
Halving every margin would take about 44.

### Which rows are drawn

- **At random.** A computer draws the rows, from a seed written down
  before anyone labels; nobody picks one. The margins hold only because
  every item had a known chance of being drawn.
- **Every year in proportion.** Each group's rows are shared between the
  years by their sizes, so a draw cannot land mostly in one year by luck.
- **Relevance in three groups, by what the AI said.** Precision needs only
  the headlines it kept. Recall rests on the ones it wrongly dropped, which
  are rare and hide among the dropped, more of them where a TTE name
  appears. So the dropped headlines are split by whether they name a TTE
  record, and get 500 of each language's 700 rows: 99 parts in 100 of
  recall's uncertainty comes from them.
- **The split of those 500.** If 3 in 100 dropped headlines that name a
  record are misses, and 1 in 200 of the rest, the best split (Neyman's:
  rows in proportion to a group's size times its spread) is about 275 and
  225. The 200 and 300 used give recall ±8.8 points in English, against
  ±8.4 for the best.
- **Equal numbers per language, not in proportion.** Chinese is about a
  quarter of what the AI handles. Drawn in proportion, the same rows would
  give Chinese ±8.5 points on relevance precision instead of ±6, ±12 on
  recall instead of ±8, and ±12 on matching instead of ±8. The combined
  score hardly pays for it: ±4.4 instead of ±4.0.
- **Matching: as many no's as yes's.** The pairs the AI turned down are
  few (about 160 with Chinese names), so 75 of them is nearly half the
  group. Only the rest is unknown, so the range is about a quarter
  narrower.
- **Extraction: whole articles.** About 195 names in 50 articles count like
  about 123 separate ones, if the names in an article go together a fifth
  of the way: ±6 rather than ±5.

### Why some rows count for more

The AI kept 1 headline in 10. Extra rows are drawn from those it dropped,
so its rare misses turn up. Each row then stands for the headlines like it:
a group of *N* headlines drawn *n* times gives each row a weight of *N* ÷
*n*, so a kept one stands for fewer, a dropped one for several hundred.
Chinese has fewer headlines but as many rows, so each of its rows stands
for fewer. Scores add rows up by what they stand for, so neither the extra
rows nor the extra Chinese ones tilt the result. Matching and extraction
do the same.

### Recall

Recall is the share of the real yeses the AI caught, so it rests on the
misses, which are rare. Each group's range is worked out on its own, by
Jeffreys' method, which stays honest even when a group shows no misses at
all; the groups are then added up by size. Where a group is small enough
that a good part of it is drawn, its range allows for that.

No misses in 300 rows does not mean none. Jeffreys' range,
`Beta(misses + ½, rows − misses + ½)`, then runs up to 0.83%: as many as
1,170 of 140,000 headlines. The formula at the top would say ±0.

### Extraction

Its range comes from redrawing the 100 articles 2,000 times, whole
articles at a time, corrected for the few articles that miss many names
(Efron's BCa).

### Agreement

On the shared rows: `kappa = (agreement seen − agreement by chance) ÷
(1 − agreement by chance)`. 1 is perfect; 0 is no better than chance.
Below 0.6, the rules are tightened and those rows labelled again. The 0.6
line is the usual one between moderate and substantial agreement (Landis
and Koch, 1977).

On 50 rows, kappa is itself unsure, by about ±0.2. Two labellers who agree
well enough for a true 0.67 come out below 0.6 about one time in four, by
chance alone. So below 0.6 means: read the split rows together and tighten
the rules, not that the labels are bad.

### How we checked it

We made up populations the size of ours, with known answers, drew each
sheet from them 2,000 times exactly as here, and scored every draw.

- On average, each score was within 0.3 points of the true value.
- The 95% ranges held the true value 94 to 96 times in 100.
- The ranges were, in points: relevance precision ±5 in English, ±6 in
  Chinese, ±4 together, and recall ±8 each, ±7 together; matching
  precision ±6 for Latin names, ±8 for Chinese, ±5 together, and recall
  ±2; extraction ±6 for precision and ±5 for recall, together.

The check runs with the tests on every change (`python -m src.eval check`).

### What rests on guesses

The made-up populations are the size of ours, but their rates are
guesses, chosen to be hard rather than flattering: how often the AI misses
(3 in 100 dropped headlines that name a record, 1 in 200 of the rest), how
often it is right (80 in 100 kept English headlines, 75 Chinese), and
Chinese's share (about a quarter). The sizes were judged on those guesses.
Once the sheets are labelled, every range is worked out from the real
counts, so a wrong guess makes a range wider or narrower than planned, not
the score wrong.

### What it cannot tell you

- Nearly every row comes from the archive's one-off run, not the nightly
  pipeline, which adds about 1 in 100; scoring the nightly pipeline means
  running it on these same rows, with no new labelling.
- Articles where the AI found no names are not on the extraction sheet, so
  extraction recall may read a little high.
- An old article whose page no longer loads is passed over for the next
  one from the same year.
- Which prompt made each older answer was not recorded.

## Relevance {#relevance}

Written from `prompts/relevance.txt` (version 0ad40ab9).

**Relevant** if the headline or summary makes it likely the article
reports a real change to a named Singapore person, organisation, building,
place, event, programme or law:

- someone died, was appointed or left a post (announced counts, even if it
  starts later), retired, married, or received a named award or honour
- an organisation was set up, merged, closed, renamed, moved, or received a
  formal award
- a building opened, closed, was demolished, renamed, given heritage status
  or changed hands: done or about to happen, not a plan years away
- a place was renamed or removed
- an event was cancelled, postponed, renamed or moved
- a programme began or ended; a law was passed, amended or repealed

**Not relevant:** opinion and analysis; people only quoted or mentioned;
pop-ups and one-off events; reactions to an announcement; routine updates;
court cases and lawsuits; foreign brands with Singapore outlets, foreign
companies with Singapore branches; plans not yet in effect, except the
appointments above.

## Extraction {#extraction}

Written from `prompts/extraction.txt` (version b44367f8), `prompts/tte/fields_brief.txt` (version 47aa50f1) and `prompts/tte/notability.txt` (version 5ee3450f).

The AI takes a Singapore person, organisation, building, place, event,
government programme or law only when the article tells something new about
it that a TTE record would hold; an award, only when the award itself changed.
It leaves out names given as background and people only quoted, and is not asked whether a name is notable. Each name it
found is highlighted where the article spells it the same way.

- **OK:** that kind of name. A person named to a post that starts later
  counts, and so does the one leaving it.
- **Wrong:** not in the article, not Singaporean, not one of those kinds, not
  a real name ("the ministry"), or nothing new about it.
- **Not worth a record:** right, but too minor for TTE. It does not count
  against the AI.

For an OK name, tap any wrong detail: not in the article; a post ("CEO") as
Occupation; a date not counted from the day the article came out, or a start
or end date for something other than the entity beginning or ending; not in
English, except a name inside a detail, which keeps the article's form with
the English in brackets.

Then add anyone it missed, one you would have marked OK or Not worth a
record, or press **Nothing missed**. Not a miss: a background name, someone
only quoted, a shorter form of a highlighted name ("Mr Chng"), or someone
the article does not name.

## Matching {#matching}

Written from `prompts/resolution.txt` (version 02d1954f).

- **Same:** the name fits and something else agrees (job, employer,
  field), with nothing contradicting it.
- **Different:** the details point to someone else. A matching name alone
  is not enough.
- **Can't tell:** not enough to decide either way.

Judge who it is, not whether the record needs updating. A Chinese name the
AI wrote in English can be wrong: go by the details.

## For every sheet {#general}

Not sure? Make your best call. Work on your own: do not compare answers
until everyone has finished.
