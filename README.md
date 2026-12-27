# Banking Compliance RAG Assistant

A retrieval-augmented assistant that answers questions about **Regulation E** (12 CFR 1005, electronic fund transfers), **Regulation Z** (12 CFR 1026, Truth in Lending) and **CFPB guidance**, with citations to the exact source chunk.

Its main feature: **it knows when guidance is no longer in effect.** In May 2025 the CFPB withdrew 67 guidance documents, a court vacated the 2024 credit card late-fee rule, and Congress nullified the 2024 overdraft rule. A normal RAG system would quote these as if they still applied. This one warns about them, down to single sentences inside the regulation text that came from the dead rules, and it says "I don't know" when the documents don't cover a question.

## Demo

| Cited answer | Warning on withdrawn guidance | "I don't know" when not covered |
|---|---|---|
| ![Cited answer](docs/answer.png) | ![Warning](docs/warning.png) | ![I don't know](docs/idk.png) |


## Key results

Measured on a **locked test set** of 24 questions that was never used for tuning (3 runs each):

| | Fully correct | Correct or partial | No-answer questions handled | False warnings |
|---|---|---|---|---|
| Dense-only baseline | 54.4% | 78.9% | 15 of 15 | 0 of 57 |
| Final system, version 1 | 71.9% | 78.9% | 15 of 15 | 0 of 57 |
| **Final system, version 2** | **64.9%** | 78.9% | 15 of 15 | 1 of 57 |

Counts are answers across the 3 runs: 5 no-answer questions × 3 = 15, and 19 lookup and no-answer questions × 3 = 57. A false warning is a "WARNING" on a lookup or no-answer question, where none was expected.

**Version 2 fixes a safety bug. Fully correct answers on the locked test fell from 71.9% to 64.9%, while correct-or-partial stayed at 78.9%.** The eCFR text still contains wording from two rules that never took effect (the vacated 2024 late fee rule and the nullified 2024 overdraft rule). Version 1 labeled it "current". Version 2 tracks status per passage, by comparing the regulation with its text from the day before each rule took effect. Given exactly those dead passages, the model warned **0 of 15 times with version 1 labels and 15 of 15 with version 2 labels**. Fully correct answers went from 41 to 37 of 57 (two fewer in each of the first two runs, the same in the third), on questions whose passages the fix doesn't touch (see [details](docs/EVALUATION.md#answer-quality-3-runs-each-mean-and-range)).

- 18 new test questions in their own split: 63.9% fully correct, 88.9% correct or partial, no false warnings. The 6 new trap questions ran 3 times each, and 16 of those 18 answers warned.
- Blind human review of 15 answers: the AI judge agreed with my grade on 11 and disagreed on 4, which is too few to tell whether it over- or under-scores. 84 of 88 claims were supported by their citations, and all 50 citations supported a claim.
- 2.9 s median and 4.7 s p95 per answer; about $0.0005 per answer.
- **Search is the main bottleneck, not the model.** Of the 22 questions version 2 got wrong or only partly right in at least 2 of 3 runs, 14 were search misses (the right passage was never retrieved) and 8 were answer misses. The exact passage is in the top 10 for only 11 of 19 locked-test questions.
- Regulation Z is the weakest area for search. Answer accuracy by area varies between sets: on the locked test, Reg Z answers were strong (5 of 6 every run) and Reg E answers were the weakest (2 to 3 of 6). The test sets are small.

Full results, what didn't work, failure analysis and data sources: **[docs/EVALUATION.md](docs/EVALUATION.md)**. How the corpus is kept up to date: [docs/UPDATING.md](docs/UPDATING.md).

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
        S["eCFR history + rule text<br/>passage-level status"] --> F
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
        QS["93 questions<br/>dev 51, locked test 24, new test 18"] --> RUN["Run each setup 3 times"]
        RUN --> J["Rule checks + Claude Sonnet 5.5 judge"]
        J --> SUM["Mean and range per setup"]
    end

    G -.-> R1
    H -.-> R2
    OUT -.-> RUN
```

## Deployment

Deployed on AWS with Amazon ECS Express Mode (Fargate behind an HTTPS load balancer), with the image in Amazon ECR and the API key in AWS Secrets Manager. See [docs/DEPLOY.md](docs/DEPLOY.md).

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


Optional: send the model calls through my [LLM gateway](https://github.com/swamini-21/llm-gateway) by setting `GATEWAY_URL` and `GATEWAY_KEY`. If Claude is down, OpenAI GPT-6 Luna answers and the app says so. I [tested two backup models](docs/EVALUATION.md#backup-model-check-llm-gateway) before choosing, and rejected the smaller one.

Tests run on every push via GitHub Actions: `python -m pytest`.

ChromaDB is an optional vector store (Docker only). Measured results use exact NumPy search; see [the Chroma check](docs/EVALUATION.md#chromadb-check).

## Stack

Python 3.12 · sentence-transformers (BAAI/bge-base-en-v1.5, BAAI/bge-reranker-base) · rank-bm25 · NumPy · Anthropic API (Claude Haiku 5.5 for answers, Sonnet 5.5 as judge) · Streamlit · pytest · Docker · GitHub Actions · optional ChromaDB

*Not legal advice.*
