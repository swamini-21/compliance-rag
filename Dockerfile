FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 HF_HOME=/app/.hf_cache

COPY requirements-docker.txt .
RUN pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements-docker.txt

# Download both models at build time so the app starts quickly
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; SentenceTransformer('BAAI/bge-base-en-v1.5'); CrossEncoder('BAAI/bge-reranker-base')"

COPY app.py .
COPY scripts/ scripts/
COPY data/corpus.jsonl data/corpus.jsonl
COPY data/index/ data/index/
COPY data/eval/ data/eval/

# Build the Chroma collection from the saved vectors (no re-embedding)
RUN python -c "import sys; sys.path.insert(0, 'scripts'); from retrieve import ChromaRetriever; ChromaRetriever()"

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]