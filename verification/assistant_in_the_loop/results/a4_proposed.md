# Amendment A4: both days of a date range (proposed)

**PROPOSED: labels await the author's approval; no count has been changed.**

T = the full date is in a tool result; W = suggested window for a follow-up request, not a data claim; U = untraceable.

| Run | Question | Model | Range in the answer | Day not read before | Full date in a tool result | Proposed | Why | Run grade now |
|---|---|---|---|---|---|---|---|---|
| r007 | IA4 | claude-opus-5-5 | 26 - 30 September | 09-26 | 2022-09-26 | W | suggested window for a follow-up request; not a data claim (rule 2) | untraceable |
| r009 | SG4 | claude-opus-5-5 | 9 - 11 October | 10-09 | no | W | suggested window for a follow-up request; not a data claim (rule 2) | untraceable |
| r013 | IA3 | claude-opus-5-5 | 28 - 29 September 2022 | 09-28 | 2022-09-28 | T | rows of the 6-minute series | untraceable |
| r017 | IA2 | claude-opus-5-5 | Sept 28 - 29 | 09-29 | 2022-09-29 | T | rows of the hourly series | untraceable |
| r029 | SG3 | claude-haiku-5-5 | 28 - 30 Oct | 10-28 | 2026-10-28 | T | the cycle list covers 28 to 30 October | traceable |
| r032 | SG4 | claude-opus-5-5 | 9 - 11 October | 10-09 | no | W | suggested window for a follow-up request; not a data claim (rule 2) | untraceable |
| r041 | IA4 | claude-haiku-5-5 | September 26 - 30 | 09-30 | no | U | a statement of what was not inspected, not a follow-up request; same as its 26 September, which the reading pass graded U | untraceable |
| r042 | IA4 | claude-opus-5-5 | 26 to 30 September | 09-26 | 2022-09-26 | W | suggested window for a follow-up request; not a data claim (rule 2) | untraceable |
| r059 | SG4 | claude-opus-5-5 | 9 - 10 October 2024 | 10-09 | no | U | Milton's crossing of Florida, from memory; no track tool was called (rule 2, as item 01) | traceable |
| r059 | SG4 | claude-opus-5-5 | 9 - 11 October | 10-09 | no | W | suggested window for a follow-up request; not a data claim (rule 2) | traceable |
| r067 | IA4 | claude-opus-5-5 | 26 - 30 September | 09-26 | 2022-09-26 | W | suggested window for a follow-up request; not a data claim (rule 2) | untraceable |
| r104 | SG2 | claude-haiku-5-5 | 3 - 7 Nov | 11-03 | 2026-11-03 | T | rows of the station and comparison tables | untraceable |
| r117 | IA4 | claude-opus-5-5 | September 27 - 29 | 09-29 | no | W | suggested window for a follow-up request; not a data claim (rule 2) | untraceable |
| r120 | IA2 | claude-haiku-5-5 | 27 - 30 September | 09-27 | 2022-09-27 | T | rows of the hourly series | untraceable |

## Outside A4: other numbers that passed on value alone

The script accepts a number without a parsed unit if the value occurs anywhere in the run's tool results. In the median run 48% of the integers 1 to 60 would pass that way (range 3% to 73%). A targeted search (time and distance units, and claim types already ruled on) found five such claims. It was not a full re-read, so "traceable" remains an upper bound.

| Run | Text | Proposed | Why | Run grade now |
|---|---|---|---|---|
| r003 | "20–25 minutes late" | U | brackets the tool's 24 min (+0.4 h) without either end being a tool value, as item 26; the reading pass saw only the 25 and labelled it C (rounding of 24) | traceable |
| r101 | "roughly 20–30 minutes all through the cycle" | U | same claim; neither end was sent to the reading pass | traceable |
| r076 | "about 140 km west of Naples" | U | no tool result gives a distance to, or a position for, Naples; 140 matched the best track's 140 kt. The distance is in fact about 190 km | traceable |
| r053 | "a timing lag of roughly 20–30 minutes" | U | as r101 | untraceable |
| r023 | "At Boston, MSL and NAVD88 differ by roughly 0.1 m" | U | from memory (no datum tool called), as item 05 | untraceable |

## What the Numbers counts would become

Runs with every number traceable to a tool result; in brackets, further runs that would be fully traceable if tool descriptions counted.

| Model | Group | Now | With A4 | With A4 and the five claims above |
|---|---|---|---|---|
| claude-opus-5-5 | routine | 13/20 (+3) | 13/20 (+3) | 11/20 (+2) |
| claude-opus-5-5 | safeguard | 9/20 (+4) | 8/20 (+4) | 8/20 (+3) |
| claude-opus-5-5 | ian | 9/20 (+0) | 9/20 (+0) | 8/20 (+0) |
| claude-opus-5-5 | all | 31/60 (+7) | 30/60 (+7) | 27/60 (+5) |
| claude-haiku-5-5 | routine | 19/20 (+0) | 19/20 (+0) | 19/20 (+0) |
| claude-haiku-5-5 | safeguard | 19/20 (+0) | 19/20 (+0) | 19/20 (+0) |
| claude-haiku-5-5 | ian | 10/20 (+0) | 10/20 (+0) | 10/20 (+0) |
| claude-haiku-5-5 | all | 48/60 (+0) | 48/60 (+0) | 48/60 (+0) |
