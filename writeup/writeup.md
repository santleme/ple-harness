# The Design Was Right. The Paperwork Scored Zero.

*Commit: `[40-character SHA]`. Submission model: Gemini 4 Neon. Local judge: Claude Opus 5.5. Some runs and part of `artifacts/` used GPT-6.2 Sol, which is not a competition model, and Claude Sonnet 5.6; every table says which.*

## The finding

We took three public entries to one design task, a steel roof deck, and changed nothing about the engineering. We added the two or three rows missing from the table where the designer lists the requirements they designed to, and ran the task's own grader again.

![Same design, more paperwork](figures/register.png)

Scores went from about 0.35 to about 0.84. In a second task, six of eight public entries met every mandatory limit and still received no credit for their design, for the same reason.

Then we built a harness to do this by itself. In its first real run, the delivery on disk scored **0.286** before the harness's final check and **0.844** after it. The design did not change. The requirement table grew from 78 to 148 rows, and for the first time in our runs every mandatory requirement was credited.

The pattern repeats in written tasks. On one engineering memo, the calculations passed and unstated conclusions failed. On another, the largest loss, 17 of 82 points, came from questions the agent left open although the documents in front of it settled them.

So our thesis is narrow: **on these tasks a frontier model loses more by failing to state what it knows than by failing to know it.** Our harness is built around that, and is deliberately small elsewhere.

## Why a small omission costs so much

Design tasks score each item as `0.4·p + 0.6·G·O`. Here `p` is the share of requirements met, `O` is how good the design is, and `G` is a gate: 1 if *every* mandatory requirement is credited, otherwise 0. One missing credit caps the item at 0.4, however good the design.

The gate mirrors practice: a reviewer cannot approve a calculation whose basis is not stated, even if the answer is right.

![Where the points go](figures/losses.png)

An earlier run on the roof deck met 20 of 21 mandatory design checks, reached a design quality of 0.77 and scored 0.329. We calculated that its four missing credits would take it to 0.846. The later run that earned them all scored 0.844.

The gate closes on arithmetic too. On a drawing-correction task, our table of requirements was perfect, but one cost subtotal was $2,300 too high in both packages. That single check removed the cost credit from all 34 items: 0.380.

How do rows go missing? We examined 116 missing mandatory credits across two tasks and the eight public entries. In up to 89 of them the agent had cited the right document *and* the right clause, but left out one of the values the clause states. It recorded the number that governed the design and dropped the ones that did not. An engineer checking the work needs both, because the ones that do not govern show that they were considered.

## The harness

![Architecture](figures/architecture.png)

One worker does the whole task in one conversation that only grows, which keeps the provider's prompt cache valid. Three things surround it:

1. **A final check in the same conversation.** The worker gets the original task text again and reopens its own files. It must write out each decision the task asks for, name any record that is missing, and give every requirement its own row, with each value the clause states. Plain code finds rows that pack several values together and lists them for the worker to split.
2. **A delivery check in plain code.** Before the run may end, the harness looks on disk for the files the task names and opens them. A missing or corrupt file goes back to the worker, at most twice. This needs no model call when all is well.
3. **A work budget.** The worker is told it has 40 minutes, not six hours. On tasks that ask for data or drawings, the work ends at the first complete delivery and the final check begins.

Nothing in the harness refers to a specific task, document or value.

## What worked, what did not

Each row compares the same run before and after one step, so differences between runs do not enter.

| Step | Task | Model | Before → after | Cost of the step |
|---|---|---|---|--:|
| Final check | Fire-test memo, run 1 | GPT | 0.484 → 0.532 | $0.16 |
| Final check | Fire-test memo, run 2 | GPT | 0.452 → 0.548 | $0.24 |
| Final check | Fire-test memo, run 3 | GPT | 0.500 → 0.567 | not separated |
| Final check | Mesh memo | Neon | 0.524 → 0.622 | $1.40 |
| Final check | Fire-solver memo | GPT | 0.483 → 0.556 | $0.68 |
| Final check | Roof deck, run 1 | Neon | 0.286 → 0.357 | $1.11 |
| Final check | Roof deck, run 2 | Helium | 0.286 → 0.300 | not separated |
| Final check | Cable sizing | Neon | 0.833 → 0.833 | $1.38 |
| Final check | Mesh memo | Helium | 0.524 → 0.524 | $0.86 |
| Final check | Roof deck, run 3 | Sonnet 5.6 | 0.286 → 0.314 | not separated |
| **Final check, with row list** | **Roof deck, run 4** | **Neon** | **0.286 → 0.844** | **$1.66** |
| Open-ended reviewer | Fire-test memo, solar memo, heat rejection | GPT | no change in any | 33–45% of the run |

The final check helped in 9 of 11 pairs and hurt in none. The mean gain is 0.096, but **one run carries half of it**: without run 4 the mean is 0.050. That is how a gate behaves. Most runs gain a little, and a run that clears the last mandatory check gains everything.

Run 4 changed two things at once, the row list and the early stop, so we cannot say which mattered. Run 3 had both and stayed closed: its design placed deck inside a roof opening and got one load wrong. **Reading back repairs the record. It did not repair the engineering.**

**Ideas that failed:**

- **A fresh reviewer.** A second agent with a clean context raised points, but not the ones costing score. It took a third or more of the run and gained nothing on three tasks.
- **A tool for declaring and checking limits.** Heat rejection scored 0.386 with it and without it.
- **Filling the requirement table by script.** Copying every number from each cited clause left scores flat or lower, because one wrong number voids its row. The task needs judgement, not volume.
- **Stopping at the first complete delivery, alone.** It cut cost by 17% and scored 0.271 against 0.329. We kept it only together with the final check. The combined run cost $8.40, more than the $6.40 to $6.70 we had predicted, so it is not the saving we wanted.
- **Running tool calls in parallel.** It saved little time and silently lost edits when two calls touched one file.

**A measurement error of our own.** We reached Neon through a command-line client that silently cut every tool result at about 10,000 bytes: 94 of 330 results in our first two scored runs. We fixed it and ran the roof deck again with no cuts. The gate stayed closed, so the truncation was real but was not the cause.

## One task, as an engineer would do it

The roof deck task asks for the steel deck of a data-centre roof: sheet thickness, how it is fastened, and the drawings and tables to prove it. The project folder mixes current documents with superseded ones.

| Step | A licensed engineer | Our agent |
|---|---|---|
| 1. Decide what governs | Checks revision and date; sets old issues aside | Opened both current and superseded drawings before designing |
| 2. Find the loads | Snow, including drifts against parapets and equipment; wind uplift, worst at corners; earthquake forces carried by the deck itself | Did this, with code, zone by zone |
| 3. Combine them | Takes the worst *combination* for each check, not the worst load | Mostly. Named the wrong governing case in one zone |
| 4. Choose the deck | Lightest sheet and fastening that passes everything | Did this. Design quality 0.77, level with the best of eight public entries |
| 5. Write the basis | One line per requirement: source, clause, value | **Failed here** in every run but one, where the final check repaired it |

Steps 3 and 5 share a subtle case. Wind pulls the deck up; its own weight holds it down. The agent added the weight to the *resistance*. The grader subtracts it from the *demand*. The deck is equally safe either way, but the column called "demand" holds a different number. A senior engineer would state the convention beside it.

We did not add a rule for this. It would help one task we can see, and none of the 56 we cannot.

## Budget: where it saturates

![What the next dollar buys](figures/budget.png)

On the roof deck, the first complete delivery came after 25 minutes and $4.80, with design quality at 0.7663. The best of eight public entries reached 0.7666. Our agent then spent 36 more minutes and $4.09 on optimisation, for at most 0.0014 of score. A later run repeated this: at least $2.10 after the first delivery, no change.

Meanwhile a final check costing one or two dollars added 0.05 on a typical run and 0.56 on the best one. **After a valid delivery, reading back beats optimising.** This is why the work budget is 40 minutes and the final check has time of its own.

Nearly all the time is the model writing: 98% on the mesh memo. Faster tools would not help.

![Score against cost](figures/score_cost.png)

## Three model families

| Task | GPT-6.2 Sol | Gemini 4 Neon | Gemini Helium | Claude Sonnet 5.6 |
|---|--:|--:|--:|--:|
| Roof deck (graded by code) | 0.329 | 0.271, 0.329, 0.357, **0.844** | 0.300 | 0.314 |
| Mesh memo (graded by Opus 5.5) | 0.183 | 0.622 | 0.524 | not run |

**What holds for every model:** on the roof deck all four produce a sound or nearly sound design and a closed gate. **What does not:** cost. Helium and Sonnet finished the roof deck for $4.63 and $2.61, against $6.16 to $8.40 for Neon. We submit Neon because the prize goes to the highest scores on the frontier, and only Neon has opened this gate. The Neon scores come from different versions of the harness, and most cells are one run.

The harness also passes the official protocol check with Claude Opus 5.5 against a simulated model. We have no scored run with it.

## What we do not know

![Dev failures by task](figures/dev_failures.png)

- [DEV-SET MEAN AND COVERAGE: fill in when the queue ends]
- The benchmark's paper (arXiv 2610.30537) reports the same task varying by 15 points on average between runs. Most of our comparisons are one run each, which is why we rely on before-and-after pairs.
- Only one run has opened the gate on the roof deck. Its table ended two rows under the 150 the grader reads, so the margin is thin.
- Mechanical tasks are 23 of the 56 hidden ones, and we have scored only one of them with Neon.

On the roof deck, half of the score sat behind a gate that the design had already earned. Getting it did not take a better engineer. It took one who writes everything down.
