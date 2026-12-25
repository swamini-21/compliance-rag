# Evaluation and results

Detailed results for the [Banking Compliance RAG Assistant](../README.md). Every number here was measured; nothing is estimated.

## Evaluation design

- **75 questions:** 44 lookups (Reg E, Reg Z, current guidance), 15 traps (questions about withdrawn, vacated, superseded or nullified documents) and 16 no-answer questions (topics outside the corpus).
- Questions were **drafted by Claude and ChatGPT and verified by me** against the source chunk for every row. Corrections are recorded in the `notes` column.
- **Locked split:** 51 dev / 24 test, chosen randomly per category with a fixed seed. The final system was chosen on dev before the test set was run. A pytest test enforces that the original test questions stay in the test split.
- Each setup was run 3 times because answers and judge grades vary between runs.


## Results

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
- **Regulation Z is the weakest area** (about 8 of 12 correct on dev). Reg Z is 35% of the corpus and its official commentary often outranks the rule text.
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

**Known label error (dev only):** Q026 still uses its original wording ("a scammer tricks a consumer into sending a P2P payment"), which does not match the CFPB FAQ it points to (the FAQ covers a scammer who gains access to the account). The model's hedged answer was arguably right and the reference was wrong. This affects dev scores by at most one question (2.5 points); the test set is unaffected.

## Data

95 official sources, downloaded by script with a manifest recording where each came from:
- Reg E and Reg Z full text from the eCFR API (as of 2026-12-16)
- 67 CFPB guidance documents withdrawn on 2025-05-12 (90 FR 20084), from the Federal Register / GovInfo
- 24 current CFPB compliance guides, FAQs and exam procedures
- The 2024 late-fee rule (vacated 2025-04-15) and the 2024 overdraft rule (nullified by Pub. L. 119-10)

Split into **7,658 chunks** (max 2,000 characters, split by section and heading). Each chunk carries its document's status, status date and source.

Finding: the current eCFR text of Reg Z still contains § 1026.62 (Overdraft credit), which came from the nullified overdraft rule. The corpus labels status per document, so those chunks are labeled current; this is a known limitation.


## Reproduce

```powershell
python scripts/run_answers.py rerank dev 1
python scripts/score_answers.py rerank dev 1
python scripts/summarize_runs.py
```
