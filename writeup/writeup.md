# The Design Was Right. The Paperwork Scored Zero.

*Commit: `[40-character SHA]`. Submission model: Gemini 4 Neon. Local judge: Claude Opus 5.5. Some diagnostic runs used GPT-6.2 Sol, which is not a competition model; every table says which.*

## The finding

We took three public entries to one design task, a steel roof deck, and changed nothing about the engineering. We added the two or three rows missing from the table where the designer lists the requirements they designed to, and ran the task's own grader again.

![Same design, more paperwork](figures/register.png)

Scores went from about 0.35 to about 0.84. In a second task, six of eight public entries met every mandatory limit and still received no credit for their design, for the same reason.

The pattern repeats in written tasks. On one engineering memo, the calculations passed and unstated conclusions failed. On another, the largest loss, 17 of 82 points, came from questions the agent left open although the documents in front of it settled them.

So our thesis is narrow: **on these tasks a frontier model loses more by failing to state what it knows than by failing to know it.** Our harness is built around that, and is deliberately small elsewhere.

## Why a small omission costs so much

Design tasks score each item as `0.4·p + 0.6·G·O`. Here `p` is the share of requirements met, `O` is how good the design is, and `G` is a gate: 1 if *every* mandatory requirement is credited, otherwise 0. One missing credit caps the item at 0.4, however good the design.

The gate mirrors practice. A reviewing engineer cannot approve a calculation whose basis is not stated, even if the answer is right.

![Where the points go](figures/losses.png)

On the roof deck, our current code met 20 of 21 mandatory design checks and reached a design quality of 0.77. It scored 0.329. With its four missing credits it would score 0.846 (calculated from the formula, not run).

How do rows go missing? We examined 116 missing mandatory credits across two tasks and the eight public entries. In up to 89 of them the agent had cited the right document *and* the right clause, but left out one of the values the clause states. It recorded the number that governed the design and dropped the ones that did not. An engineer checking the work needs both, because the ones that do not govern show that they were considered.

## The harness

![Architecture](figures/architecture.png)

One worker does the whole task in one conversation that only grows, which keeps the provider's prompt cache valid. Three things surround it:

1. **A final check in the same conversation.** The worker gets the original task text again and reopens its own files. It must write out each decision the task asks for, name any record that is missing, and give every requirement its own row, with each value the clause states.
2. **A delivery check in plain code.** Before the run may end, the harness looks on disk for the files the task names and opens them. A missing or corrupt file goes back to the worker, at most twice. This needs no model call when all is well.
3. **A work budget.** The worker is told it has 40 minutes, not six hours.

Nothing in the harness refers to a specific task, document or value.

## What worked, what did not

Each row compares the same run before and after one step, so differences between runs do not enter. For heat rejection, the "before" version was rebuilt from the final files.

| Step | Task | Model | Before → after | Cost of the step |
|---|---|---|---|--:|
| Final check | Fire-test memo, run 1 | GPT | 0.484 → 0.532 | $0.16 |
| Final check | Fire-test memo, run 2 | GPT | 0.452 → 0.548 | $0.24 |
| Final check | Fire-test memo, run 3 | GPT | 0.500 → 0.567 | not separated |
| Final check | Mesh memo | Neon | 0.524 → 0.622 | $1.40 |
| Final check | Roof deck | Neon | 0.286 → 0.357 | $1.11 |
| Open-ended reviewer | Fire-test memo, solar memo, heat rejection | GPT | no change in any | 33–45% of the run |

The final check helped in five of five pairs, by 0.076 on average. **This is weaker than it looks.** Three pairs are the same task, and its wording changed between runs. We had also set ourselves a rule of six pairs on tasks we had not studied, and ran out of model quota before meeting it.

**Ideas that failed:**

- **A fresh reviewer.** A second agent with a clean context raised points, but not the ones that were costing score. It cost a third or more of the run and gained nothing on three tasks, so we removed it.
- **A tool for declaring and checking limits.** Heat rejection scored 0.386 with it and 0.386 without it. One of the two failures was a disagreement with the grader about a single operating condition out of 180. We chose not to fit the harness to that.
- **Filling the requirement table by script.** Copying every number from each cited clause left scores flat or lower, because one wrong number voids its row. The task needs judgement, not volume.
- **Stopping at the first complete delivery.** It cut cost by 17%, less than we predicted: the model moved its polishing to before the delivery. The score was 0.271 against 0.329, one run each, which proves nothing either way.
- **Running tool calls in parallel.** It would have saved at most 220 of 1,643 seconds of tool time, and it silently lost edits when two calls touched one file.

**A measurement error of our own.** We reached Neon through a command-line client that cut every tool result at about 10,000 bytes without telling us: 94 of 330 results in our first two scored runs. We found it by reading raw logs, fixed it, and ran the roof deck again with no cuts. The gate stayed closed. The truncation was real, but it was not the cause.

## One task, as an engineer would do it

The roof deck task asks for the steel deck of a data-centre roof: sheet thickness, how it is fastened, and the drawings and tables to prove it. The project folder mixes current documents with superseded ones.

| Step | A licensed engineer | Our agent |
|---|---|---|
| 1. Decide what governs | Checks revision and date; sets old issues aside | Opened both current and superseded drawings before designing |
| 2. Find the loads | Snow, including drifts against parapets and equipment; wind uplift, worst at corners; earthquake forces carried by the deck itself | Did this, with code, zone by zone |
| 3. Combine them | Takes the worst *combination* for each check, not the worst load | Mostly. Named the wrong governing case in one zone |
| 4. Choose the deck | Lightest sheet and fastening that passes everything | Did this. Design quality 0.77, level with the best of eight public entries |
| 5. Write the basis | One line per requirement: source, clause, value | **Failed here.** Three met requirements were not credited |

Steps 3 and 5 share a subtle case. Wind pulls the deck up; its own weight holds it down. The agent added the weight to the *resistance*. The grader subtracts it from the *demand*. The safety check is the same inequality either way, so the deck is equally safe. But the table has a column called "demand", and the two conventions put different numbers in it. A senior engineer would state the convention beside the number. The agent reported the uncombined pressure in two of three runs.

We did not add a rule for this. It would help one task we can see, and it teaches the model nothing about the 56 we cannot.

## Budget: where it saturates

![What the next dollar buys](figures/budget.png)

On the roof deck, the first complete delivery came after 25 minutes and $4.80, with design quality at 0.7663. The best of eight public entries reached 0.7666. Our agent then spent 36 more minutes and $4.09 on optimisation, for at most 0.0014 of score. A later run repeated this: at least $2.10 after the first delivery, no change.

Meanwhile a final check costing about a dollar added 0.07 to 0.10. **After a valid delivery, reading back beats optimising.** This is why the work budget is 40 minutes and the final check has time of its own.

Nearly all the time is the model writing: 98% on the mesh memo. Faster tools would not help. The cache matters more: a restart re-reads up to 150,000 tokens, and losing the cached prefix would add about $0.40 each time.

## Two model families

| Task | GPT-6.2 Sol | Gemini 4 Neon |
|---|--:|--:|
| Roof deck (graded by code) | 0.329 | 0.271, 0.329, 0.357 |
| Mesh memo (graded by Opus 5.5) | 0.183 | 0.622 |

On the design task both families fail the same way: a sound design and a closed gate. On the memo they differ widely. Neon spent 22 minutes and 6.5 million tokens where GPT spent 6 minutes and 1.1 million. We read this as effort spent on the source documents, but one run each cannot separate that from chance. The three Neon scores on the roof deck come from different versions of the harness.

The harness also passes the official protocol check with Claude Opus 5.5 against a simulated model. We have no scored run with it.

## What we do not know

- We scored six of the 29 public tasks with any model, and two with Neon. We do not know our dev-set mean.
- The benchmark's paper (arXiv 2610.30537) reports the same task varying by 15 points on average between runs. Most of our comparisons are one run each, which is why we rely on before-and-after pairs.
- Mechanical tasks are 23 of the 56 hidden ones, and we have scored only one of them with Neon.

The headroom is clear. On the roof deck, half of the score sits behind a gate that the design had already earned. Getting it does not need a better engineer. It needs one who writes everything down.
