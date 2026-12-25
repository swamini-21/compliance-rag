# Banking Compliance RAG Assistant

A retrieval-augmented assistant that answers questions about **Regulation E** (12 CFR 1005, electronic fund transfers), **Regulation Z** (12 CFR 1026, Truth in Lending) and **CFPB guidance**, with citations to the exact source chunk.

Its main feature: **it knows when guidance is no longer in effect.** In May 2025 the CFPB withdrew 67 guidance documents, a court vacated the 2024 credit card late-fee rule, and Congress nullified the 2024 overdraft rule. A normal RAG system would quote these as if they still applied. This one warns about them, and it says "I don't know" when the documents don't cover a question.

## Demo

| Cited answer | Warning on withdrawn guidance | "I don't know" when not covered |
|---|---|---|
| ![Cited answer](docs/answer.png) | ![Warning](docs/warning.png) | ![I don't know](docs/idk.png) |

## Architecture

```mermaid
flowchart TB
    subgraph Ingest["Offline: data pipeline"]
        A["eCFR API<br/>Reg E + Reg Z XML"] --> D
        B["Federal Register / GovInfo<br/>67 withdrawn CFPB documents"] --> D
        C["CFPB website<br/>24 current guides + vacated and nullified rules"] --> D
        D["Manifest<br/>source + status per document"] --> E["Chunker<br/>7,658 chunks, max 2,000 chars"]
        E --> F["corpus.jsonl<br/>text + citation + status"]
        F --> G["bge-base embeddings<br/>NumPy index, optional Chroma"]
        F --> H["BM25 keyword index"]
    end

    subgraph Query["Online: answering a question"]
        Q["User question<br/>Streamlit app"] --> R1["Dense search<br/>top 50"]
        Q --> R2["BM25 search<br/>top 50"]
        R1 --> RRF["Reciprocal Rank Fusion"]
        R2 --> RRF
        RRF --> RR["Cross-encoder re-ranker<br/>top 30 to top 5"]
        RR --> P["Prompt: 5 chunks with status<br/>rules: cite, warn, or say I don't know"]
        P --> L["Claude Haiku 5.5"]
        L --> OUT["Answer with citations<br/>WARNING if a source is not current"]
    end

    subgraph Eval["Evaluation"]
        QS["75 questions<br/>dev 51, locked test 24"] --> RUN["Run each setup 3 times"]
        RUN --> J["Rule checks + Claude Sonnet 5.5 judge"]
        J --> SUM["Mean and range per setup"]
    end

    G -.-> R1
    H -.-> R2
    OUT -.-> RUN
```

## Results (measured)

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

## Failure analysis

- **Plain-language questions miss the regulation's wording.** "A debit card they did not ask for" vs. "unsolicited issuance"; "a phone conversation" vs. "authorized only by a writing". Retrieval misses the chunk and the system says "I don't know". Next step: query rewriting before search.
- **One trap missed on test (Q040):** the withdrawn 2020 remittance COVID statement was never retrieved, so the answer described the current remittance rules instead of mentioning the withdrawn relief. Not a harmful answer, but it missed the point.
- **Regulation Z is the weakest area** (about 8 of 12 correct on dev). Reg Z is 35% of the corpus and its official commentary often outranks the rule text.
- **Strict chunk-level retrieval metrics undercount.** Search often finds the right section through its commentary or a CFPB guide that restates the rule, and the answer is still correct.

## Data

95 official sources, downloaded by script with a manifest recording where each came from:
- Reg E and Reg Z full text from the eCFR API (as of 2026-12-16)
- 67 CFPB guidance documents withdrawn on 2025-05-12 (90 FR 20084), from the Federal Register / GovInfo
- 24 current CFPB compliance guides, FAQs and exam procedures
- The 2024 late-fee rule (vacated 2025-04-15) and the 2024 overdraft rule (nullified by Pub. L. 119-10)

Split into **7,658 chunks** (max 2,000 characters, split by section and heading). Each chunk carries its document's status, status date and source.

Finding: the current eCFR text of Reg Z still contains § 1026.62 (Overdraft credit), which came from the nullified overdraft rule. The corpus labels status per document, so those chunks are labeled current; this is a known limitation.

## Evaluation design

- **75 questions:** 44 lookups (Reg E, Reg Z, current guidance), 15 traps (questions about withdrawn, vacated, superseded or nullified documents) and 16 no-answer questions (topics outside the corpus).
- Questions were **drafted by Claude and ChatGPT and verified by me** against the source chunk for every row. Corrections are recorded in the `notes` column.
- **Locked split:** 51 dev / 24 test, chosen randomly per category with a fixed seed. The final system was chosen on dev before the test set was run. A pytest test enforces that the original test questions stay in the test split.
- Each setup was run 3 times because answers and judge grades vary between runs.

## Run it

```powershell
# Local (Windows, GPU optional)
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
# put ANTHROPIC_API_KEY=... in a .env file (never commit it)
python scripts/build_index.py        # builds data/index (about 2 min on GPU)
streamlit run app.py
```

```powershell
# Docker (CPU); build the index first, as above
docker build -t compliance-rag .
docker run --rm -p 8501:8501 --env-file .env compliance-rag
# optional: use ChromaDB as the vector store
docker run --rm -p 8501:8501 --env-file .env -e VECTOR_STORE=chroma compliance-rag
```

Measured results use exact NumPy search. Chroma is an alternative vector store: on the 51 dev questions it returned an identical top 10 for 48 and an average top-50 overlap of 97.3% compared with exact search (`scripts/check_chroma.py`).

Reproduce the evaluation:
```powershell
python scripts/run_answers.py rerank dev 1
python scripts/score_answers.py rerank dev 1
python scripts/summarize_runs.py
```

Tests run on every push via GitHub Actions: `python -m pytest`.

## Stack

Python 3.12 · sentence-transformers (BAAI/bge-base-en-v1.5, BAAI/bge-reranker-base) · rank-bm25 · NumPy · Anthropic API (Claude Haiku 5.5 for answers, Sonnet 5.5 as judge) · Streamlit · pytest · Docker · GitHub Actions · optional ChromaDB

*Not legal advice.*
