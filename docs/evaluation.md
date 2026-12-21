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

- **Relevance:** about 2,800 headlines, about 700 in each language. Is
  each one worth a look for TTE? Yes or No, from the headline and summary
  alone, as the AI judges it.
- **Extraction:** 300 articles: 50 English, 50 Chinese, 100 Malay, 100
  Tamil. For each name the AI found: OK, Wrong, or Not worth a record; any
  wrong detail tapped; and any name it missed added.
- **Matching:** about 570 pairs. Is the one in the news the same as the TTE
  record? Same, Different, or Can't tell.

Matching is two steps. A name search (trigrams) offers up to five TTE
records whose names are close enough, and the model picks one of them, or
none. The sheet scores the pick.

### Start to finish

**1. What there is, and what is drawn from it.** Every item the AI has
answered, 2015 to now, sits in one group. Each group is drawn at random,
from a seed written down first, each year given rows in proportion to its
size. Counted on 13 December 2026 (Malay and Tamil: answered by Gemini from
a random 4,000 and 5,500 of their archive; see **Malay and Tamil**, below):

| Sheet | Group | English | Chinese | Malay | Tamil |
|---|---|---:|---:|---:|---:|
| Relevance | the AI kept it | 200 of 15,641 | 200 of 12,300 | all, about 190 | all, about 210 |
| | dropped, names a TTE record | 200 of 81,671 | 200 of 31,374 | | |
| | dropped, names none | 300 of 108,912 | 300 of 45,371 | | |
| | dropped, not split | | | 500 of about 3,800 | 500 of about 5,300 |
| Extraction | articles it found names in | 50 of 9,902 | 50 of 2,934 | 100 of about 190 | 100 of about 210 |
| Matching | pairs it matched | 75 of 2,204 | 75 of 744 | all, about 60 | all, about 60 |
| | pairs it turned down | 75 of 533 | 75 of 250 | all, about 70 | all, about 80 |

Matching's English and Chinese columns are by the name's script: Latin
names, Chinese names.

**2. Labelled.** Librarians mark every drawn row by the rules on the
Evaluation page, never seeing the AI's answer for relevance or matching.
Everyone marks the same first rows (50 headlines, 50 pairs, 20 articles);
the rest are dealt out, one person each.

**3. Agreement first.** On those shared rows, kappa: how often two people
agree, once agreement by chance is taken out. At 0.6 or more, the labels
are used. Below, that sheet's rules are tightened and the shared rows
labelled again.

**4. Counted.** Per language and sheet, two figures. Precision: of the rows
the AI said yes to, the share the labellers also said yes to. Recall: of
everything really a yes, the share the AI caught. Each row counts for the
items it stands for, its group's size divided by the rows drawn from it.
For example, in English: 164 of the 200 kept headlines marked relevant is
precision 82%. Recall then needs the misses: say 6 of the 200 dropped rows
naming a record, each standing for 408 headlines (81,671 ÷ 200), and 1 of
the 300 others, standing for 363. That is about 2,813 missed in all,
against about 12,826 caught (82% of 15,641): recall 82%.

**5. Given a range.** Each figure gets its 95% range, the span the figure
for everything falls in 95 times in 100: for the example, precision 77–87%
and recall about 72–92%. How each range is worked out is in **The maths,
and how we checked it**, below.

**6. Said in one statement**, with the figures per language under it
(**What comes out**, below).

### How the rows are drawn

Nothing is chosen by hand. Each language (for matching, each script of the
name) is drawn on its own, the same number of rows each, so each can be
scored as surely as the others: how sure a score is depends on the rows
drawn, not on how many items there are. How many items each group holds is
counted again at the draw and written in `data/eval/0-sampling.md`.

The AI's misses are rare and hide where a TTE name appears, so dropped
headlines naming a TTE record are drawn harder. "Names" is mechanical: the
title or summary holds an active TTE record's name in its own language, of
seven characters or more in English and three or more in Chinese. A name
found in more than 1 headline in 100 of its language ("Singapore", 新加坡)
is left out, as too common to point to anything. Each row's weight puts
its group back in proportion when the scores are added up, and the total
counts each language by its size. An extraction
article whose page will not give its text, most behind a paywall, stays in
the sample, and its text is pasted in by hand (`data/eval/3-extraction-texts-to-fill.xlsx`);
passing it over would leave paywalled stories out. The draw writes all of this down, with the random seed, in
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

Each step gets two figures, because one alone misleads: **precision**, how
often the AI was right when it said yes, and **recall**, how much of what
was really a yes it caught. The result can then be said in one statement
(the figures here are made up):

> We checked the AI against librarians on a random sample of its answers
> from 2015 to 2026, in English, Chinese, Malay and Tamil: 2,800
> headlines, 300 articles (N names) and 570 name–record pairs. Each figure
> has a 95% confidence interval: the range the figure for everything the
> AI handled falls in, 95 times in 100.
>
> - Relevance: of the headlines it flagged, 80% were worth a look
>   (76–84%); of those worth a look, it flagged 85% (78–92%).
> - Extraction: of the names it pulled out, 80% were right (74–86%); it
>   found 85% of the names it should have (80–90%).
> - Matching: when it matched a name to a TTE record, it was right 90% of
>   the time (85–95%); of the right matches among the records the search
>   offered, it made 95% (93–97%).
>
> Labellers agreed well on the rows they all marked (kappa 0.7).

Under it, the same figures for each language, whose ranges are wider. And
with it, three things, or it claims too much:

- **Which AI.** For English and Chinese, nearly every answer is from the
  archive's one-off run on the internal model: 98% of the extraction rows
  and 82% of the matching rows. Malay and Tamil are all Gemini's. So the
  statement is about the pipeline's AI, and only Malay and Tamil's
  figures are Gemini's.
- **Matching scores the pick, not the search.** A right record the search
  never offered is a miss the sheet cannot see. The search was measured
  once, over 146 names: it offered the right record for 80 in 100. Report
  that on its own.
- **Extraction recall may read a little high**, since articles where the AI
  found no names are not drawn.

How sure, in each language: about ±5 to 6 points on relevance precision,
±6 to 8 on matching precision, ±6 to 9 on extraction (English to Chinese).
Both languages together: about ±4, ±5 and ±6. Recall rests on rare misses,
so its range is wider: on relevance ±10 in English, ±7 in Chinese, ±7
together. Drawn 2,000 times from made-up populations with our real group
sizes and known answers, each score was within 0.5 points of the truth on
average, and its range held the truth 94 to 96 times in 100
(`python -m src.eval check`, run with the tests on every push). The error
rates in those populations are guesses until the sheets are labelled.

Alongside, the Evaluation page shows, from the desk's own decisions, the
share of suggested changes reviewers accepted, by field, language and week.

### Malay and Tamil

Berita Harian and Tamil Murasu joined the feed on 16 October 2026, so the
AI has answered too few of them to sample: about 45 articles with names in
each. Their archive, collected since, has never been through the AI. So a
sample of it goes through the nightly pipeline's own Gemini steps first,
written only to files (`python -m src.eval sea`), and is then labelled like
the rest.

| | Malay | Tamil |
|---|---:|---:|
| Headlines for relevance, of those collected | 4,000 of 44,304 | 5,500 of 17,757 |
| Kept, expected | about 210 | about 210 |
| Articles for extraction and matching | 100 | 100 |

Why these sizes: on the live feed Gemini kept about 5 Malay headlines in
100 and 4 Tamil, so these give about 210 kept each, for relevance precision
within about ±6, as Chinese. Their articles carry fewer names, about 1.7
each, so 100 articles give about 165 names (extraction within about ±6.5)
and about 60 matched pairs (matching within about ±9).

The cost: about 490 Gemini requests (95 relevance, 200 extraction, up to
200 resolution), from the free daily allowance the nightly pipeline also
uses, so a few at a time over two to three weeks. Then about 7 hours of
labelling for each language, by someone who reads it.

Not quite like for like. English and Chinese were answered by the
archive's internal model, Malay and Tamil by Gemini. Their headline is the
page's own, often reworded from the printed one the feed carries, and their
summary the article's first sentence. And their archive has gaps: Tamil
Murasu's pages before 2022 mostly no longer load, and Berita Harian's start
in 2018.

To run it: `python -m src.eval sea run --requests 10`, a few times a day,
until `python -m src.eval sea status` says nothing is left. Best in the
morning: Gemini's daily allowance resets at about 4 pm Singapore time
(midnight in California) and the pipeline runs at midnight and again at
noon, so a morning run spends what the night left over, less what the
noon run needs, and the next night starts afresh. A run that meets the daily cap stops and keeps every answer;
the next one carries on. Each language's 100 articles are drawn only once
all its headlines are answered. The answers stay in `data/eval/sea/` on
this PC, outside git, so copy the folder somewhere now and then.

Or by hand: `python -m src.eval sea csv` writes `data/eval/sea/prompts.csv`,
one row per article, with the prompt and its text in one cell; the task,
language, paper and id; and the model (filled in as the pipeline's, with
"by hand"). It has no answer column: whatever answers the prompts adds one,
under any name, and that is the column read back (the first one added; a
status column after it is not read). If the answered file comes back
under another name, name it: `python -m src.eval sea csv --answers
data/eval/sea/<its name>.csv`. A relevance row is one headline, answered
True or False: the pipeline's rules unchanged, but asked of one headline
rather than a batch of 100, and for that one word rather than a list of
ids. Extraction and matching rows are one article each, as the pipeline
asks, answered with the model's JSON. With the answers in, run the
command again: they are checked and kept with the rest, and the file is
written again with what is left. A row whose answer fails comes back, with
the reason in its note. Each step needs the last
one's answers, so the file grows a step at a time: extraction's rows
appear once a language's headlines are all answered, matching's once its
articles are. Save it as CSV UTF-8, or the Malay and Tamil text is lost.

Asked one at a time, the model may keep more than it does in a batch of
100 (on English, smaller batches found more), so relevance answered by
hand is not quite the pipeline's. Each answer records how many headlines
it was asked with, so the two can be scored apart: 3,200 Malay headlines
were answered by a run, in batches of 100, before the CSV.

The sample was drawn on 13 December 2026, and its first 1,000 Malay
headlines answered the same day: Gemini kept 47. Once every answer is in,
Malay and Tamil are added to the sheets, and labelled with the rest.

Every answer was in on 17 December 2026. On each sheet, Malay and Tamil
rows come after the English and Chinese ones, so the rows everyone shares
(the first) stay English and Chinese, and each Malay or Tamil row goes to
one person who reads it. With one reader for each, there is no agreement
figure for Malay or Tamil; with two, they would need shared rows of their
own. The Malay relevance score is also given each way it was asked: 3,200
headlines a hundred to a request, 800 one at a time.

### Time

About 11 hours in all, counting the shared rows twice: roughly 3¼ hours on
relevance (about 8 seconds a row), 2 on matching (about 20 seconds), 6 on
extraction (about 3 minutes an article). Five and a half hours each for two
labellers.

### What it cannot tell you

- For English and Chinese, nearly every row comes from the archive's
  one-off run on the internal model, not the nightly pipeline on Gemini;
  scoring Gemini on them means running it on the same rows, with no new
  labelling.
- Matching is scored on the records the search offered, not on records it
  missed.
- Articles where the AI found no names are not on the extraction sheet, so
  extraction recall may read a little high.
- Which prompt made each older answer was not recorded.
- Malay and Tamil have no agreement figure while one person reads each.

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

One page that fills in: *relevance, extraction and matching are right X, Y
and Z% of the time and catch P, Q and R% of what they should, each with its
range (the statement under **What comes out** in part 1); reviewers accept
N% of what the desk suggests; users score it S out of 100; it ran on M of P
nights.*

## Commands

```bash
python -m src.eval sheets                       # draw the three sheets (fetches the extraction pages, 10 s apart, about 20 minutes)
python -m src.eval online publish --no-fetch    # put them on the Evaluation page, in place of any earlier draw
python -m src.export --mark-evaluator EMAIL     # let someone label (they sign out and in again)
python -m src.eval online pull                  # the labels back
python -m src.eval online results               # score them, and show the report on the page
python -m src.eval check                        # the scoring tried on made-up data with known answers
python -m src.eval sea run --requests 10        # Malay and Tamil: their sample through Gemini, a few requests at a time
python -m src.eval sea status                   # how far that has got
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
figures, the survey's statements, and Malay and Tamil's sample with its
Gemini run and its rows on the sheets. Not built: a single command for
the one-page result, and whatever efficiency needs once it is decided.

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
and Chinese now, each drawn on its own and in equal numbers, so each can be
scored on its own. Malay and Tamil come from a sample of their archive,
put through the AI first, and each of their rows goes to one person who
reads the language.

For relevance and matching you never see the AI's answer. Your labels are
compared with its answers on the PC that holds them, and only the scores
come back here.

Everyone labels the same first rows: 50 headlines, 50 pairs and 20
articles. That shows how far labellers agree. The rest are dealt out, one
person each.

## The maths, and how we checked it {#maths}

We label a sample, not everything. So every score comes with a range: how
far the true score, over everything, could be from the sample's. The parts
below follow on from each other: how far off a score can be, how many rows
that needs, which rows, and whether the labels themselves can be trusted.

### 1. How far off a score can be

`m = 1.96 × √(p × (1 − p) ÷ n)`

You check n = 200 headlines and mark 160 right, so p = 160 ÷ 200 = 0.8.
Then m = 1.96 × √(0.8 × 0.2 ÷ 200) = 0.055. The page shows 80 ± 5.5: the
true score is between 74.5 and 85.5.

Why it looks like this. √(p × (1 − p) ÷ n) is how far a random sample's
score typically lands from the true one. n is at the bottom, so more rows
make it smaller. p × (1 − p) is largest at p = 0.5, so scores near 50 are
the least sure. If you drew many samples, 95 in 100 would land within 1.96
of those typical distances; so with 1.96, the range holds the true score
95 times in 100. (2.58 would make it 99 in 100, with wider ranges.)

### 2. How many rows

`n = 1.96² × p × (1 − p) ÷ m²`

The same formula turned round. For ±5 (m = 0.05) on a score near 80 (p =
0.8): n = 3.84 × 0.16 ÷ 0.0025 ≈ 250. m is squared, so halving it takes
four times the rows.

Relevance gives 200 rows to each group it scores precision on, for about
±5.5. Matching gives 75 pairs (about ±7) and extraction 50 articles a
language (±6 to ±9), because their rows are slower: about 20 seconds a pair
and 3 minutes an article, against 8 seconds a headline. In all, about 11
hours of labelling. Halving every range would take about 44.

### 3. Which rows

Part 1 only holds if the rows are picked at random. A computer picks them,
from a seed recorded before labelling, and each year gets rows in
proportion to its size. Two choices bend that on purpose.

**Equal rows per language,** so each language gets its own score. For
relevance this is close to proportion anyway: Chinese is 44% of what the AI
kept. It matters for matching and extraction, where Chinese is about a
quarter. In proportion, Chinese names would get 38 of the 150 matched
pairs, so by part 1 ±11 instead of ±8; Chinese articles would get 23 of the
100, so ±13 instead of ±9. Too wide to tell whether Chinese does worse.

**Extra rows where the AI said no.** Recall asks: of the headlines really
worth a look, how many did the AI keep? Its misses hide among the 267,000
it dropped, and they are rare: we guess 3 in 100 of those that name a TTE
record, and 1 in 200 of the rest. So relevance takes 200 kept headlines in
each language but 500 dropped: 200 that name a TTE record, where misses
are likelier, and 300 others. Even so, that finds only about 8 misses in
each language, which is why recall has the widest ranges. Matching takes
75 pairs the AI said yes to and 75 it said no to.

### 4. Putting the extra rows back in proportion

`w = N ÷ n`

Part 3 gave some groups more rows than their share; counted plainly, they
would count too much. So each row counts for the items it stands for: N is
the items in its group, n the rows drawn from it. The AI kept 15,641
English headlines and 200 are drawn, so each row stands for 78. It dropped
108,912 that name no record and 300 are drawn, so each stands for about
360. Adding rows up by w gives the score you would get had every group
been drawn in proportion.

It is also why English recall is less sure than Chinese: each English
dropped row stands for more headlines, so each miss found moves the score
more.

### 5. Recall, when misses are rare

`Beta(misses + ½, rows − misses + ½)`

Part 1 breaks on a count of zero. 0 misses in 300 rows gives p = 0 and m =
0: "no misses, certainly", which is wrong. Jeffreys' range, above, does the
same job as part 1, a range for "so many out of so many", but holds up on
small counts. For 0 in 300 it gives 0 to 0.83%: up to 900 misses in those
108,912 headlines. Each group's range is found this way, then the groups
are added up with the weights in part 4.

### 6. Extraction: names come in bunches

`n_eff = names ÷ (1 + (k − 1) × ρ)`

One article has several names, and a hard article trips the AI on several
at once. So names from the same article tell you less than names from
different articles. k is names per article: about 4.1 in English, 3.0 in
Chinese. ρ is how strongly one article's names go together, from 0 (not at
all) to 1 (all right or all wrong); we guess 0.2. In English, 50 articles
hold about 205 names: 205 ÷ (1 + 3.1 × 0.2) ≈ 127. Put 127 into part 1 as
n and the range is ±6, not the ±5 that 205 would give.

The range itself is found by redrawing the 100 articles at random 2,000
times, whole articles at a time, scoring each redraw, and taking the middle
95 in 100 of those scores.

### 7. Can the labels be trusted?

`kappa = (a − c) ÷ (1 − c)`, where `c = y₁ × y₂ + (1 − y₁) × (1 − y₂)`

Everything above assumes the labels are right. So everyone labels the same
first rows, and we see how often they agree. a is how often two labellers
agree. But most rows are no, so they would agree a lot even by guessing: c
is that chance agreement, worked out from y₁ and y₂, how often each says
yes. Kappa is the agreement left once chance is taken out: 1 is perfect, 0
is no better than chance.

If each says yes to 20% of rows, c = 0.2 × 0.2 + 0.8 × 0.8 = 0.68. If they
agree on 90%, kappa = (0.90 − 0.68) ÷ (1 − 0.68) = 0.69. Below 0.6, the
usual cut-off (Landis and Koch, 1977), the rules are tightened and the rows
labelled again.

Kappa on few rows is itself unsure. Two people who truly agree at 0.67
could score from 0.41 to 0.89 on 50 rows. The shared rows are about half
English and half Chinese, and each person gets only rows in a language
they read, so two who read only English share about 25: there, anywhere
from 0.26 to 1.00. So a low kappa means: read the rows they split on, not
that the labels are bad.

### 8. Does it work?

We made up archives with our real group sizes, counted on 13 December 2026,
and answers we set; drew and scored each sheet 2,000 times exactly as
above; and compared. Scores were within 0.5 points of the truth on
average, and the ranges held the true value 94 to 96 times in 100, against
the 95 promised in part 1. This runs with the tests
(`python -m src.eval check`).

The ranges came out: relevance precision ±5 English, ±6 Chinese, ±4
together; relevance recall ±10 English, ±7 Chinese, ±7 together; matching
precision ±6 Latin names, ±8 Chinese, ±5 together, recall ±1 to ±3;
extraction ±6 precision, ±5 recall, together.

The error rates in those made-up archives, and ρ, are guesses. The real
ranges come from the real labels, so a wrong guess changes how wide a
range turns out, not the score.

### What it cannot tell you

- Nearly every row is from the archive's one-off run, not the nightly
  pipeline.
- Articles where the AI found no names are not drawn, so extraction recall
  may read a little high.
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
