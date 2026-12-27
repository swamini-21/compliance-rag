import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "scripts"))

import httpx2
import streamlit as st
from retrieve import RerankRetriever
from answer import answer, load_chunks, IDK

st.set_page_config(page_title="Banking Compliance Assistant")
st.title("Banking Compliance Assistant")
st.caption("Answers from Regulation E, Regulation Z and CFPB guidance, with citations. "
           "Flags withdrawn, vacated, superseded or nullified sources. Not legal advice.")

def safe(text):
    return text.replace("$", "\\$")   # Streamlit treats $...$ as math, which breaks "$50 ... $500"

@st.cache_resource
def get_retriever():
    return RerankRetriever(store=os.environ.get("VECTOR_STORE", "numpy"))

question = st.text_input("Ask a question",
                         placeholder="How long does a consumer have to report an EFT error?")
if question:
    with st.spinner("Searching and answering..."):
        hits = get_retriever().search(question, k=5)
        try:
            text, usage, stop = answer(question, [cid for cid, _ in hits])
        except httpx2.HTTPError:  # only raised when the LLM gateway is in use
            st.error("The assistant is temporarily unavailable. Please try again in a minute.")
            st.stop()

    if getattr(usage, "used_fallback", False):
        st.info("Claude was unavailable, so a smaller backup model wrote this answer. Check it against the sources.")

    if text.lstrip("* ").upper().startswith("WARNING"):
        st.warning(safe(text))
    elif text.startswith(IDK):
        st.info(safe(text))
    else:
        st.markdown(safe(text))

    st.subheader("Sources")
    chunks = load_chunks()
    for cid, score in hits:
        c = chunks[cid]
        label = c["status"].upper() + (" (PARTLY NOT IN EFFECT)" if c.get("not_in_effect") else "")
        with st.expander(f"{cid} · {c['citation']} · {label}"):
            st.caption(f"{c['doc_title']} · source last checked {c.get('last_checked') or 'unknown'}")
            if c["status"] != "current":
                st.error(f"Status: {c['status']} on {c.get('status_date', '')} ({c.get('status_source', '')})")
            for n in c.get("not_in_effect", []):
                st.error(f"Not in effect ({n['status']} on {n['status_date']}, added by the {n['title']}):")
                for dead, before in zip(n["sentences"], n.get("replaces") or [None] * len(n["sentences"])):
                    st.markdown(f"- ~~{safe(dead)}~~" + (f"  \n  In effect before that rule: {safe(before)}" if before else ""))
            st.write(safe(c["text"]))