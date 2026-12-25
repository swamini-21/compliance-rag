# Banking Compliance RAG Assistant

A retrieval-augmented assistant that answers questions about **Regulation E** (12 CFR 1005, electronic fund transfers), **Regulation Z** (12 CFR 1026, Truth in Lending) and **CFPB guidance**, with citations to the exact source chunk.

Its main feature: **it knows when guidance is no longer in effect.** In May 2025 the CFPB withdrew 67 guidance documents, a court vacated the 2024 credit card late-fee rule, and Congress nullified the 2024 overdraft rule. A normal RAG system would quote these as if they still applied. This one warns about them, and it says "I don't know" when the documents don't cover a question.

## Demo

| Cited answer | Warning on withdrawn guidance | "I don't know" when not covered |
|---|---|---|
| ![Cited answer](docs/answer.png) | ![Warning](docs/warning.png) | ![I don't know](docs/idk.png) |


## Key results

Measured on a **locked test set** of 24 questions that was never used for tuning (3 runs each):

| | Fully correct | No-answer questions handled | False warnings |
|---|---|---|---|
| Dense-only baseline | 54.4% | 100% | 0% |
| **Final system** | **71.9%** | 100% | 0% |

- Every answer that cited a withdrawn, vacated, superseded or nullified source carried a warning: **42 of 42** across all final-system runs.
- 75-question evaluation set with trap and no-answer questions, a locked dev/test split, and an LLM judge that was spot-checked by hand.
- Known weaknesses: small test set (19 answerable questions), plain-language questions that miss the regulation's wording, and Regulation Z as the weakest area.

Full results, what didn't work, failure analysis and data sources: **[docs/EVALUATION.md](docs/EVALUATION.md)**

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
