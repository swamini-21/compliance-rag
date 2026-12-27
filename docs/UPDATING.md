# Keeping the corpus up to date

Regulations and CFPB guidance change. This project does **not** refresh itself automatically.
Every source carries a `last_checked` date (shown in the app under each source), which is the day it
was downloaded and its status was checked. All 95 sources were last checked on 2026-12-18.
The regulation text is the eCFR version of 2026-12-16.

## What can change, and how it is caught

| Change | Where it shows up | What to do |
|---|---|---|
| Reg E or Reg Z is amended | eCFR `titles.json` shows a newer `up_to_date_as_of` date | Re-download the regulation and rebuild |
| CFPB withdraws or replaces guidance | A Federal Register notice from the CFPB (as in 90 FR 20084, May 2025) | Add the documents to the withdrawal CSV with status, date and source, then rebuild |
| A court vacates a rule, or Congress nullifies it under the Congressional Review Act | Court order or public law; the eCFR may keep the dead text | Add the rule to `RULES` in `scripts/mark_dead_text.py`, download the regulation as of the day before the rule took effect, then rebuild |
| A guidance page moves or disappears | Download fails or returns a landing page | `resolve_landing_pages.py` / Wayback fallback in `download_url_docs.py` |

## Refresh steps

Run from the repo root with the venv active.

1. `python scripts/download_ecfr.py` (latest Reg E and Reg Z)
2. `python scripts/download_cfpb_notice.py`, `python scripts/parse_withdrawal_notice.py`,
   `python scripts/download_fr_docs.py`, `python scripts/download_url_docs.py` (guidance and its status)
3. `python scripts/build_manifest.py` (one row per source; check the flags it prints)
4. `python scripts/download_ecfr_history.py` and `python scripts/mark_dead_text.py`
   (passage-level status for text added by rules that never took effect; review
   `data/passage_status_review.csv`)
5. Chunk and build: `chunk_regulations.py`, `chunk_fr_docs.py`, `chunk_other_docs.py`, `build_corpus.py`,
   then `python scripts/build_index.py baseline`
6. `python -m pytest`, then rerun the evaluation on dev. If anything in the corpus changed, the
   locked test numbers in the README are from the old corpus: rerun test once and report it as a new version.

Chunk ids are numbered in order, so new regulation text can shift them. Before trusting new scores,
check the expected passages of the eval questions with `python scripts/show_chunk.py <id>`.

## Known gaps

- Nobody is alerted when a source changes. A scheduled job that compares eCFR dates and searches the
  Federal Register for new CFPB notices would close this gap; it is out of scope for this project.
- Passage-level status covers the two dead 2024 rules in the corpus (the credit card late fee rule
  and the overdraft rule). Other partial changes inside a document would need the same treatment.
