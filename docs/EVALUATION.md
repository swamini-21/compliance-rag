# Evaluation and results

Detailed results for the [Banking Compliance RAG Assistant](../README.md). Every number here was measured; nothing is estimated.

There are two versions. [Version 2](#version-2-december-26-2026) fixes how the status of regulation text is tracked and adds more measurement. The version 1 results below it are kept as they were.

## Version 2 (December 26, 2026)

Version 2 came from a review of version 1. It fixes one safety bug, measures much more, and adds 18 new test questions. **It does not make the assistant more accurate, and I don't claim it does.**

### What changed

1. **Passage-level status (the safety fix).** In version 1, status was set per document, so every chunk of Reg Z was labeled "current". But the eCFR text still contains wording from two rules that never had legal force: the 2024 credit card late fee rule (vacated by a court on 2025-04-15) and the 2024 overdraft rule (nullified by Congress, Pub. L. 119-10, 2025-05-09). That included the $8 late fee limit and all of § 1026.62. Version 1 presented that text as current law.
   - `scripts/download_ecfr_history.py` downloads Reg E and Reg Z as they stood the day before each rule took effect (2024-05-13 and 2025-09-30).
   - `scripts/mark_dead_text.py` marks a sentence as dead if it is **not** in that older text **and** it appears in the rule's own amendment text. When a dead sentence is a changed version of an older sentence (for example "$41" became "$43"), the older sentence is kept as the wording that stayed in effect. Sentences where only filler words changed are not marked.
   - Result: 74 chunks affected (47 by the late fee rule, 27 by the overdraft rule). 10 are entirely dead and now carry the rule's status. 64 are partly dead: the model sees only the dead sentences wrapped in a `NOT IN EFFECT` marker, followed by the older wording where one exists. In total, 219 dead sentences: 101 with the older wording shown, and 118 that are new text with nothing to restore. The app shows them crossed out.
   - Limit: the "older wording" is the eCFR text on the day before the rule took effect. A few dollar amounts in it (the $30/$41 safe harbors) are normally adjusted for inflation each year, and later adjustments may not be in the corpus.
2. **Code guardrail.** If an answer cites a non-current source without a warning, `add_missing_warning` adds one. It was added with the LLM gateway (see below) and is part of every version 2 run.
3. **More measurement:** retrieval scores by category, warnings by status type, false and missed "I don't know" answers, citation checks, latency and cost per answer (`scripts/report_v2.py`), and a blind human review of the judge.
4. **Q026 label fixed.** The question now matches the CFPB FAQ it points to. Dev only.
5. **18 new test questions** (Q101–Q120, minus 2 dropped repeats), in their own split, `test_new`. The original locked test is unchanged. They were drafted with ChatGPT. Claude matched each to its source passage, checked the answers against the passages, and removed or replaced the ones that repeated existing questions. I reviewed them.
6. **Source freshness:** every chunk has a `last_checked` date, shown in the app. See [UPDATING.md](UPDATING.md) for how to refresh the corpus.

### Did the status fix work?

The normal runs can't show this well. For most dead-rule questions, search returns the rule document itself, which was always labeled vacated or nullified. So I took search out of the picture (`scripts/oracle_status_check.py`). For the 5 trap questions about dead regulation text, the model got exactly those passages. Each question was answered 3 times with version 1 labels and 3 times with version 2 labels:

| Same dead passages, same model | Answers that warned |
|---|---|
| Version 1 labels | **0 of 15** |
| Version 2 labels | **15 of 15** |

With version 1 labels, the model stated the dead rules as fact. Example: "A very large financial institution is an insured depository institution … with total assets of more than $10,000,000,000", with no warning.

### Answer quality (3 runs each, mean and range)

| Set | Version | Fully correct | Correct or partial | Traps warned | No-answer handled | False warnings |
|---|---|---|---|---|---|---|
| Locked test (24) | v1 | 71.9% (68–74) | 78.9% | 12 of 15 | 15 of 15 | 0 of 57 |
| Locked test (24) | **v2** | **64.9% (63–68)** | 78.9% | 12 of 15 | 15 of 15 | 1 of 57 |
| Dev (51) | v1 | 75.0% (72–78) | 91.7% | 30 of 30 | 33 of 33 | 0 of 123 |
| Dev (51) | v2 | 73.3% (70–78) | 95.0% | 30 of 30 | 32 of 33 | 0 of 123 |
| New test (18) | v2 | 63.9% (58–75) | 88.9% | 16 of 18 | 18 of 18 | 0 of 36 |

Percentages are the mean over 3 runs (range in brackets). Counts are answers across all 3 runs: for example, the locked test has 5 trap questions, so 15 trap answers. A false warning is a "WARNING" on a lookup or no-answer question, where none was expected.

**Fully correct answers on the locked test fell from 41 to 37 of 57** (runs: 14, 14, 13 in version 1 and 12, 12, 13 in version 2). Correct-or-partial stayed at 15 of 19 in every run. Search returned the same passages in both versions, and none of the questions that changed touch a passage the status fix marked:
- Q004 and Q016 went from correct to partial. The answers were worded more loosely or left out one detail.
- In one run, Q005 mentioned the nullified overdraft rule (with a warning) instead of saying "I don't know". It was wrong in both versions.

This fits the run-to-run variance seen before, but it is a drop, and I can't rule out an effect from the longer prompt. With 19 questions, one question is 5 points.

On dev, Q026 went from incorrect in all 3 runs to correct in all 3 after the label fix.

### Retrieval (top passages for each question; the same in every run)

| Set | Exact passage in top 5 | Exact passage in top 10 | Right document in top 5 | MRR@10 |
|---|---|---|---|---|
| Locked test (19 with sources) | 10 | 11 | 17 | 0.262 |
| Dev (40) | 20 | 25 | 35 | 0.368 |
| New test (12) | 6 | 7 | 8 | 0.336 |

By category on dev, exact passage in the top 5: Reg E 8 of 13, Reg Z 4 of 12, guidance 3 of 5, traps 5 of 10 (all 10 traps find the right document). Reg Z is the weakest area for search (recall@10 0.46). Exact-passage scores undercount, because other passages often state the same rule. Full tables: `python scripts/eval_retrieval.py v2 <split>`.

### Warnings by status type (version 2)

| Expected source | Locked test | Dev | New test |
|---|---|---|---|
| Withdrawn guidance | 3 of 4 traps | 8 of 8 | 2 of 2 |
| Vacated (late fee rule) | – | 1 of 1 | 1 of 1 |
| Nullified (overdraft rule) | 1 of 1 | 1 of 1 | 1 of 1 |
| Partly dead regulation passage | – | – | 1–2 of 2 (Q112: search missed the passage, so the answer was "I don't know") |

The miss on the locked test is Q040: the withdrawn document was never retrieved. Every version 2 answer that cited a non-current source carried a warning (59 of 59). With the guardrail that is now guaranteed by code, so it is no longer a measure of the model.

### Search misses vs answer misses (version 2)

Every question version 2 got wrong or only partly right in at least 2 of its 3 runs. "Search miss": no expected passage was retrieved (for traps, any chunk of the expected document counts). "Answer miss": the right source was retrieved, but the answer fell short.

| Set | Question | Category | Verdicts (3 runs) | Type |
|---|---|---|---|---|
| dev | Q002 EFT error investigation days | Reg E | 3 partial | answer miss |
| dev | Q003 Extending an EFT investigation | Reg E | 3 partial | answer miss |
| dev | Q017 Unsolicited credit cards | Reg Z | 2 partial, 1 correct | search miss |
| dev | Q024 Rescinding a home equity loan | Reg Z | 3 partial | search miss |
| dev | Q027 Payroll cards and compulsory use | guidance | 2 partial, 1 correct | search miss |
| dev | Q031 Overdraft opt-in proof | trap | 2 partial, 1 correct | answer miss |
| dev | Q067 ATM receipts | Reg E | 2 partial, 1 correct | search miss |
| dev | Q069 Offsetting card debt from deposits | Reg Z | 3 incorrect | search miss |
| dev | Q070 Ability to pay before a limit increase | Reg Z | 3 partial | search miss |
| dev | Q071 Crediting mortgage payments | Reg Z | 3 incorrect | search miss |
| test | Q004 Longer investigation limits | Reg E | 2 partial, 1 correct | answer miss |
| test | Q005 Unsolicited debit card | Reg E | 3 incorrect | search miss |
| test | Q016 Remittance errors and cancellation | Reg E | 3 partial | answer miss |
| test | Q035 Earned wage access | trap | 3 partial | answer miss |
| test | Q040 Remittance COVID statement | trap | 3 incorrect | search miss |
| test | Q052 Allocating payments above the minimum | Reg Z | 3 incorrect | search miss |
| test | Q066 Recurring payments authorized by phone | Reg E | 3 incorrect | search miss |
| new test | Q102 ATM fee notice | Reg E | 2 partial, 1 correct | search miss |
| new test | Q104 HELOC disclosure timing | Reg Z | 2 partial, 1 incorrect | search miss |
| new test | Q111 Overdraft compulsory-use exception | trap | 2 partial, 1 correct | answer miss |
| new test | Q112 Overdraft credit vs overdraft service | trap | 3 incorrect | search miss |
| new test | Q114 Negative option circular | trap | 2 partial, 1 correct | answer miss |

**Summary: 22 persistent failures, 14 search misses and 8 answer misses.** This confirms the version 1 finding: search is the main bottleneck, and all 7 Reg Z failures are search misses. The answer misses are almost all "partial" answers that left out one condition. By area, Reg Z is weakest for search; on the locked test, Reg Z answers were strong (5 of 6 every run) and Reg E answers were the weakest (2 to 3 of 6).

### Abstention and citations (version 2)

| | Locked test | Dev | New test |
|---|---|---|---|
| False "I don't know" on answerable questions | 8.8% (1–2 of 19) | 5.0% (2 of 40) | 5.6% (0–1 of 12) |
| Missed "I don't know" on unanswerable questions | 0 of 5 | 0–1 of 11 | 0 of 6 |
| Citations that point to a retrieved passage | 100% | 100% | 100% |
| Answer cites an expected passage | 54% | 52% | 47% |
| Answer cites the expected document | 87% | 90% | 71% |

### Blind human review of the judge

I graded 15 answers myself (sampled from run 1 of dev and test, spread over categories). The judge's verdicts were hidden. Tools: `scripts/make_review_sheet.py` and `scripts/judge_agreement.py`.

- **Agreement with the Sonnet 5.5 judge: 11 of 15.** In 3 of the 4 disagreements, the judge was stricter than me (partial where I said correct). In 1, it was more lenient.
- **Supported claims: 84 of 88** factual claims were backed by the cited passages.
- **Citation precision: 50 of 50** citations supported at least one claim.

The judge disagreed with my rating on four items. The sample is too small to establish whether it systematically over- or under-scores.

### Latency and cost (version 2, laptop with RTX 4060)

| | Median | 95th percentile |
|---|---|---|
| Retrieval | 0.70 s | 0.82 s |
| Answer generation (Claude Haiku 5.5) | 2.2 s | 3.9 s |
| End to end | 2.9 s | 4.7 s |

About 3,400 input and 400 output tokens per answer: **$0.00054 per answer**, $0.013 per run of the 24-question test set. That covers answer generation only; the Sonnet judge used for scoring is not included. (The earlier "$0.017 for 34 answers" figure was the first 34-question dev run of version 1.)


## Evaluation design (version 1)

- **75 questions:** 44 lookups (Reg E, Reg Z, current guidance), 15 traps (questions about withdrawn, vacated, superseded or nullified documents) and 16 no-answer questions (topics outside the corpus).
- Questions were **drafted by Claude and ChatGPT and verified by me** against the source chunk for every row. Corrections are recorded in the `notes` column.
- **Locked split:** 51 dev / 24 test, chosen randomly per category with a fixed seed. The final system was chosen on dev before the test set was run. A pytest test enforces that the original test questions stay in the test split.
- Each setup was run 3 times because answers and judge grades vary between runs.


## Version 1 results (December 20, 2026)

Final system: hybrid search (BM25 + dense embeddings, fused with Reciprocal Rank Fusion) → cross-encoder re-ranker → Claude Haiku 5.5 answer with citations.

**Locked test set** (24 questions, never used for tuning; 3 runs each, mean and range):

| System | Fully correct | Correct or partial | Traps warned | No-answer handled | False warnings |
|---|---|---|---|---|---|
| Dense-only baseline | 54.4% (53–58) | 78.9% | 86.7% | 100% | 0% |
| **Final (hybrid + re-rank)** | **71.9% (68–74)** | 78.9% | 80% | 100% | 0% |

**Dev set** (51 questions; 3 runs each):

| System | Fully correct | Correct or partial | False "I don't know" | Traps warned | No-answer handled | False warnings |
|---|---|---|---|---|---|---|
| Dense only | 74.2% (72–75) | 87.5% | 12.5% | 100% | 100% | 0% |
| Hybrid | 73.3% (72–75) | 90.8% | 8.3% | 100% | 100% | 0% |
| Hybrid + re-rank | 75.0% (72–78) | 91.7% | 7.5% | 100% | 100% | 0% |

**Safety check:** across all final-system runs (dev and test), every answer that cited a withdrawn, vacated, superseded or nullified source began with a warning: **42 of 42**.

Cost: generating 34 answers cost about $0.017 with Haiku 5.5 (about $0.0005 per answer).

How to read these numbers honestly:
- The test set has 19 answerable questions, so one question moves the score by about 5 points. The test gain is clear but the sample is small.
- On dev, hybrid search and re-ranking mainly reduced false "I don't know" answers; fully-correct rates overlap.
- Answers are graded by an LLM judge (Claude Sonnet 5.5) against verified reference answers. I spot-checked the judge and found it occasionally wrong (example: it marked a correct answer partial because it could not see document IDs), so treat scores as approximate.


## What did not work (also measured)

- **Cross-encoder re-ranker:** no measurable gain over hybrid on the first 27-question dev set (hybrid 21 vs re-rank 20 correct). On the final 51-question dev set it was on par with hybrid (75.0% vs 73.3% fully correct, overlapping ranges); the test run compared the final system only with the dense baseline. Kept in the pipeline, but I can't claim it adds accuracy on its own.
- **Adding title and heading to each chunk before embedding (`embed_text`):** no gain (MRR 0.378 → 0.323, 21 → 20 correct). Reverted to plain text.
- **ChromaDB on Windows:** crashed with an access violation (likely a library conflict with Anaconda Python). Replaced with exact NumPy search, which is fast and exact at 7,658 chunks. Chroma works inside Docker and is available as an option (see below).


## ChromaDB check

Measured results use exact NumPy search. Chroma is an alternative vector store: on the 51 dev questions it returned an identical top 10 for 48 and an average top-50 overlap of 97.3% compared with exact search (`scripts/check_chroma.py`).

## Backup model check (LLM gateway)

The app can call Claude through my [LLM gateway](https://github.com/swamini-21/llm-gateway), which switches to another model when Claude is down. Before allowing that here, I ran the 51 dev questions with only each backup model. Search and prompt were the same.

| Dev set | Claude Haiku 5.5 (3 runs) | OpenAI GPT-6 Luna (1 run) | Local Qwen 3.5 4B (1 run) |
|---|---|---|---|
| Fully correct | 75.0% | 60.0% (24 of 40) | 65.0% (26 of 40) |
| Traps warned | 100% | 80% (8 of 10) | **30% (3 of 10)** |
| No-answer handled | 100% | 91% (10 of 11) | **45% (5 of 11)** |
| False warnings | 0% | 0% (0 of 30) | 0% (0 of 30) |
| False "I don't know" | 7.5% | 7.5% (3 of 40) | 0% (0 of 40) |

**Guardrail.** The prompt asks the model to warn about sources that are no longer in effect, but the status is in our own data, so code can check it. If an answer cites such a source without a warning, `add_missing_warning` in `scripts/answer.py` adds one. Applied to the saved answers (`scripts/check_guard.py`):

| Traps warned | Model alone | With guardrail | New false warnings |
|---|---|---|---|
| GPT-6 Luna | 8 of 10 | 9 of 10 (the last answer was "I don't know") | 0 of 30 |
| Qwen 3.5 4B | 3 of 10 | 10 of 10 | 2 of 30 |

It changes nothing in the published Claude results, because every answer that cited such a source already carried a warning.

**Decision.** GPT-6 Luna is the backup, with the guardrail and a notice that a backup model wrote the answer. If both providers fail, the app says it is unavailable. The local model is not used: the guardrail fixes its warnings, but it still answered 6 of 11 questions that the documents don't cover.

**Limits.** One run per backup on a small set. GPT-6 Luna is still weaker than Claude: fewer fully correct answers, and it answered one question it should have declined.

## Failure analysis

- **Plain-language questions miss the regulation's wording.** "A debit card they did not ask for" vs. "unsolicited issuance"; "a phone conversation" vs. "authorized only by a writing". Retrieval misses the chunk and the system says "I don't know". Next step: query rewriting before search.
- **One trap missed on test (Q040):** the withdrawn 2020 remittance COVID statement was never retrieved, so the answer described the current remittance rules instead of mentioning the withdrawn relief. Not a harmful answer, but it missed the point.
- **Regulation Z is the weakest area for search**, and on dev for answers too (about 8 of 12 correct in version 1). Reg Z is 35% of the corpus and its official commentary often outranks the rule text. On the locked test, though, Reg Z answers were strong (5 of 6 in every version 2 run) and Reg E answers were the weakest (2 to 3 of 6).
- **Strict chunk-level retrieval metrics undercount.** Search often finds the right section through its commentary or a CFPB guide that restates the rule, and the answer is still correct.


### Wrong page or misread? (per-failure classification)

Every question the final system got wrong or only partly right in at least 2 of its 3 runs, classified by whether retrieval returned an expected source ("misread": the model had the right source but the answer fell short) or not ("wrong page": retrieval missed it). For traps, any chunk from the expected document counts as the right source.

| Split | Question | Category | Verdicts (3 runs) | Failure type |
|---|---|---|---|---|
| dev | Q002 EFT error investigation days | Reg E lookup | 3 partial | misread |
| dev | Q003 Extending an EFT investigation to 45 days | Reg E lookup | 3 partial | misread |
| dev | Q024 Rescinding a home equity loan | Reg Z lookup | 3 partial | wrong page |
| dev | Q026 P2P scam payment | guidance lookup | 3 incorrect | misread (reference answer error, see below) |
| dev | Q031 Overdraft opt-in proof | trap | 3 partial | misread |
| dev | Q061 Credit card add-on marketing | trap | 2 partial, 1 correct | misread |
| dev | Q062 Refinanced student loans | trap | 2 partial, 1 correct | misread |
| dev | Q069 Offsetting card debt from deposits | Reg Z lookup | 3 incorrect | wrong page |
| dev | Q070 Ability to pay before a limit increase | Reg Z lookup | 2 partial, 1 incorrect | wrong page |
| dev | Q071 Crediting mortgage payments | Reg Z lookup | 3 incorrect | wrong page |
| test | Q005 Unsolicited debit card | Reg E lookup | 3 incorrect | wrong page |
| test | Q035 Earned wage access | trap | 3 partial | misread |
| test | Q040 Remittance COVID statement | trap | 3 incorrect | wrong page |
| test | Q052 Allocating payments above the minimum | Reg Z lookup | 3 incorrect | wrong page |
| test | Q066 Recurring payments authorized by phone | Reg E lookup | 3 incorrect | wrong page |

**Summary:** 15 persistent failures: 8 wrong page, 7 misread. On the unseen test set, 4 of 5 are retrieval misses, so **retrieval is the main bottleneck** for new questions. The misreads are mostly "partial" answers that left out one condition from the reference answer.

**Known label error (dev only, fixed in version 2):** in version 1, Q026 used wording ("a scammer tricks a consumer into sending a P2P payment") that did not match the CFPB FAQ it points to (the FAQ covers a scammer who gains access to the account). The model's hedged answer was arguably right and the reference was wrong. Version 2 rewords the question; it is now answered correctly in all 3 runs.

## Data

95 official sources, downloaded by script with a manifest recording where each came from:
- Reg E and Reg Z full text from the eCFR API (as of 2026-12-16)
- 67 CFPB guidance documents withdrawn on 2025-05-12 (90 FR 20084), from the Federal Register / GovInfo
- 24 current CFPB compliance guides, FAQs and exam procedures
- The 2024 late-fee rule (vacated 2025-04-15) and the 2024 overdraft rule (nullified by Pub. L. 119-10)

Split into **7,658 chunks** (max 2,000 characters, split by section and heading). Each chunk carries its document's status, status date and source.

Finding: the current eCFR text still contains wording from the vacated late fee rule and the nullified overdraft rule (for example § 1026.62 and the $8 late fee). Version 1 labeled status per document, so that text was labeled current. Version 2 tracks status per passage (see [Version 2](#version-2-december-26-2026)). All sources were last checked on 2026-12-18; see [UPDATING.md](UPDATING.md).


## Reproduce

```powershell
python scripts/run_answers.py rerank dev 1
python scripts/score_answers.py rerank dev 1
python scripts/summarize_runs.py
```

Version 2:

```powershell
python scripts/download_ecfr_history.py
python scripts/mark_dead_text.py
python scripts/build_corpus.py
foreach ($s in "dev","test","test_new") { foreach ($r in 1,2,3) { python scripts/run_answers.py v2 $s $r; python scripts/score_answers.py v2 $s $r } }
python scripts/eval_retrieval.py v2 test
python scripts/report_v2.py v2 test
python scripts/oracle_status_check.py 3
```
