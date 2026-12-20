import json
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
MODEL = "claude-haiku-5-5"
IDK = "I don't know based on the provided documents."
SYSTEM = f"""You are a banking compliance assistant for Regulation E, Regulation Z and CFPB guidance.
Answer ONLY from the sources provided. Do not use outside knowledge.
Rules:
1. Cite every claim with its source id in square brackets, e.g. [REG-1005-0025].
2. If the sources do not answer the question, reply exactly: {IDK}
3. Each source shows its status. If you rely on a source whose status is not "current",
   start your answer with "WARNING:" and state that it is withdrawn, superseded, vacated
   or nullified, with the date and reason shown.
4. Keep answers under 150 words."""

CHUNKS = {}
def load_chunks():
    if not CHUNKS:
        for line in open("data/corpus.jsonl", encoding="utf-8"):
            c = json.loads(line)
            CHUNKS[c["chunk_id"]] = c
    return CHUNKS

def format_source(c):
    status = c["status"]
    if status != "current":
        status += f" on {c.get('status_date', '')} ({c.get('status_source', '')})"
        if c.get("superseded_by"):
            status += f"; superseded by {c['superseded_by']}"
    return f"[{c['chunk_id']}] {c['doc_title']} | {c['citation']} | status: {status}\n{c['text']}"

client = Anthropic()

def answer(question, chunk_ids):
    chunks = load_chunks()
    context = "\n\n---\n\n".join(format_source(chunks[i]) for i in chunk_ids)
    resp = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": f"Sources:\n\n{context}\n\nQuestion: {question}"}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    return text, resp.usage, resp.stop_reason