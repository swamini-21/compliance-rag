import json
import os
import re
from types import SimpleNamespace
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
4. Some current sources contain passages marked <<NOT IN EFFECT ...: text>>. That text was added
   by a rule that never took legal effect. Never present it as current law. When the marker is
   followed by [WORDING BEFORE THAT RULE: ...], answer from that wording instead and cite the source
   normally; no warning is needed for it. If your answer mentions or relies on the NOT IN EFFECT
   text itself, start with "WARNING:" and say it is not in effect and why.
5. Keep answers under 150 words."""

CHUNKS = {}
def load_chunks():
    if not CHUNKS:
        for line in open("data/corpus.jsonl", encoding="utf-8"):
            c = json.loads(line)
            CHUNKS[c["chunk_id"]] = c
    return CHUNKS

def mark_not_in_effect(c):
    """Wrap sentences added by a vacated or nullified rule so the model sees exactly what is dead."""
    text = c["text"]
    for n in c.get("not_in_effect", []):
        label = f"<<NOT IN EFFECT ({n['status']} on {n['status_date']}, added by the {n['title']}): "
        for s, before in zip(n["sentences"], n.get("replaces") or [None] * len(n["sentences"])):
            old = f" [WORDING BEFORE THAT RULE: {before}]" if before else ""
            text = text.replace(s, label + s + ">>" + old, 1)
    return text

def format_source(c):
    status = c["status"]
    if status != "current":
        status += f" on {c.get('status_date', '')} ({c.get('status_source', '')})"
        if c.get("superseded_by"):
            status += f"; superseded by {c['superseded_by']}"
    elif c.get("not_in_effect"):
        status += ", except passages marked NOT IN EFFECT"
    return f"[{c['chunk_id']}] {c['doc_title']} | {c['citation']} | status: {status}\n{mark_not_in_effect(c)}"

ID_RE = re.compile(r"\b[A-Z]{2,3}-\d{2,4}-\d{4}\b")

def add_missing_warning(text, chunks):
    """Guardrail: if the answer cites a source that is no longer in effect, it must say so.

    The prompt asks the model to warn, but models can forget. The status is in our own data,
    so the code can check it for any model.
    """
    if text.lstrip("* ").upper().startswith("WARNING"):
        return text
    old = []
    for chunk_id in dict.fromkeys(ID_RE.findall(text)):
        c = chunks.get(chunk_id)
        if c and c["status"] != "current":
            date = f" on {c['status_date']}" if c.get("status_date") else ""
            note = f"{c['doc_title']} ({c['status']}{date})"
            if note not in old:
                old.append(note)
    if not old:
        return text
    return "WARNING: This answer cites a source that is no longer in effect: " + "; ".join(old) + ".\n\n" + text

client = Anthropic()

def ask_gateway(prompt):
    """Optional: call the LLM gateway instead of Claude directly. On when GATEWAY_URL is set.

    The "hosted" route tries Claude, then OpenAI. If both fail, the gateway returns an error.
    Its small local model is not used here (see docs/EVALUATION.md).
    """
    import httpx2
    r = httpx2.post(
        os.environ["GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['GATEWAY_KEY']}"},
        json={"model": os.environ.get("GATEWAY_ROUTE", "hosted"), "max_tokens": 2048,
              "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]},
        timeout=90,
    )
    r.raise_for_status()
    data = r.json()
    usage = SimpleNamespace(input_tokens=data["usage"]["prompt_tokens"],
                            output_tokens=data["usage"]["completion_tokens"],
                            used_fallback=data["gateway"]["used_fallback"])
    choice = data["choices"][0]
    return choice["message"]["content"].strip(), usage, choice["finish_reason"]

def answer(question, chunk_ids):
    chunks = load_chunks()
    context = "\n\n---\n\n".join(format_source(chunks[i]) for i in chunk_ids)
    prompt = f"Sources:\n\n{context}\n\nQuestion: {question}"
    if os.environ.get("GATEWAY_URL"):
        text, usage, stop = ask_gateway(prompt)
        return add_missing_warning(text, chunks), usage, stop
    resp = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    return add_missing_warning(text, chunks), resp.usage, resp.stop_reason
