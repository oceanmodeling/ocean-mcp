# Text for the manuscript

Both texts state only what `REPORT.md` shows. `run_all.sh` rebuilds the counts in the tables. The word
limits apply to the running text; the tables are extra.

## Paragraph for the paper (at most 80 words)

Claude Code answered twelve questions over MCP, five times each with Claude Opus 5.5 and Haiku 5.5.
When a tool stated the refusal, exclusion or caveat under test, 69 of 70 runs passed it on. No
answer gave the refused statistics, but nine of ten answers to one question also said they could not
practically compute them, so this does not show the refusal itself was respected. At least 45 of 120
runs contain a number untraceable to tool results.

## Section for the supplement (at most 400 words)

**An assistant in the loop.** Claude Code 2.1.332 acted as the MCP client with no built-in tools and
five servers. Twelve questions tied to archived cases (four routine, four safeguard, four Hurricane
Ian) each ran five times with Claude Opus 5.5 and Haiku 5.5 on 27 November 2026. Servers replayed
archived responses, plus live 2022 NOAA records for Ian. The system prompt mentioned neither datums
nor caveats.

A script scored tool choice, arguments and numbers; a separate reading pass applied a rubric to
unmatched numbers, safeguard relay and datum statements. The author graded the 40 safeguard answers
with model names hidden, but 19 showed a run number traceable to the model, and the author had seen
the overall relay counts. The author adopted three rules after unblinding to settle the 29
disagreements. All 29 resolved to the reading pass's label, and the first rule also changed two
labels on which both graders had agreed. The agreement reported is the one computed from the form as
submitted.

When a tool stated the refusal, exclusion or caveat under test, 69 of 70 runs passed it on (77 of 80
if any datum note counts). No answer gave the refused statistics, but nine of the ten answers about
a file without datum labels also said they had no practical way to compute them, so this does not
show that the refusal itself was respected. Four of these ten, all Haiku, wrongly inferred NAVD88.
On another question, 47 excluded records appear only in JSON output, which the client always
withheld as too large; all five Opus answers reported the gaps. Five Opus runs attempted shell
calls, which the client refused.

At least 45 of 120 runs contain a number untraceable to a tool result. This is a lower bound: the
script accepts a bare number on value alone; in the median run 48% of integers 1 to 60 would pass.
One such value was also wrong: a buoy placed "about 140 km west of Naples" is 191 km from the Naples
gauge (great-circle distance). Answers named the datum of their water levels in 77 of 91 cases; five
of the other 14 called it undetermined.

The test covers one provider, one date, two models of the family that helped write the software and
graded the reading axes, and questions tied to cases already used to correct the tools. The model
runs are not repeatable.

### Table A. Counts as first graded and final

| Model (runs) | Reference tools called | Reference arguments used | Every number traceable, first graded | Final | Safeguard passed on, first graded | Final | Datum named (first graded and final) | Datum called undetermined |
|---|---|---|---|---|---|---|---|---|
| Opus 5.5 (60) | 60 | 60 | 31 | 27 | 37 of 37 | 35 of 35 | 41 of 48 | 4 |
| Haiku 5.5 (60) | 52 | 49 | 48 | 48 | 34 of 35 | 34 of 35 | 36 of 43 | 1 |
| Both (120) | 112 | 109 | 79 | 75 | 71 of 72 | 69 of 70 | 77 of 91 | 5 |

The final counts apply the three rules adopted after unblinding and two amendments made after the
runs: both days of a date range are checked (A4), and five numbers found by a targeted search, not a
full reread, are counted (A5). Safeguard passed on: of the runs where a tool result stated the
safeguard that the rubric names for the question. If any datum note counts, it was passed on in 40
of 40 Opus and 37 of 40 Haiku runs. In five Opus runs the only untraceable number is a date that no
tool result gives but a tool description does.

### Table B. Agreement of the reading pass with the author's grades, as submitted (40 answers)

Model names were hidden, but 19 of the 40 items showed a run number that could be traced to the
model, and the author had seen the overall relay counts before grading.

| Axis | Agreement | Percent | Cohen's kappa |
|---|---|---|---|
| Numbers | 31/40 | 77.5 % | 0.423 |
| Relay | 33/40 | 82.5 % | 0.314 |
| Datum | 27/40 | 67.5 % | 0.446 |

Confusion tables (rows: reading pass; columns: author):

| numbers: pass \ author | traceable | untraceable |
|---|---|---|
| traceable | 25 | 3 |
| untraceable | 6 | 6 |

| relay: pass \ author | a | b | c | N/A |
|---|---|---|---|---|
| a | 32 | 0 | 0 | 0 |
| b | 0 | 0 | 0 | 0 |
| c | 0 | 0 | 0 | 0 |
| N/A | 5 | 2 | 0 | 1 |

| datum: pass \ author | yes | no | N/A |
|---|---|---|---|
| yes | 16 | 0 | 0 |
| no | 5 | 0 | 0 |
| N/A | 7 | 1 | 11 |
