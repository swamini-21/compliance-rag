from answer import add_missing_warning, format_source, SYSTEM, IDK

def make_chunk(status, **extra):
    c = {"chunk_id": "OG-02-0000", "doc_title": "Circular 2024-05", "citation": "89 FR 80075",
         "status": status, "text": "Some text."}
    c.update(extra)
    return c

def test_withdrawn_source_shows_status_and_date():
    s = format_source(make_chunk("withdrawn", status_date="2025-05-12", status_source="90 FR 20084"))
    assert "[OG-02-0000]" in s
    assert "withdrawn on 2025-05-12" in s
    assert "90 FR 20084" in s

def test_superseded_source_names_replacement():
    s = format_source(make_chunk("withdrawn", status_date="2025-05-12", status_source="x",
                                 superseded_by="FR Doc. 2025-19671"))
    assert "superseded by FR Doc. 2025-19671" in s

def test_current_source_has_plain_status():
    assert "status: current\n" in format_source(make_chunk("current"))

def test_prompt_contains_idk_and_warning_rules():
    assert IDK in SYSTEM
    assert "WARNING:" in SYSTEM

CHUNKS = {"OG-02-0001": make_chunk("withdrawn", status_date="2025-05-12"),
          "REG-1005-0025": make_chunk("current")}

def test_guardrail_adds_a_missing_warning():
    out = add_missing_warning("Banks must keep proof [OG-02-0001].", CHUNKS)
    assert out.startswith("WARNING:")
    assert "Circular 2024-05 (withdrawn on 2025-05-12)" in out
    assert out.endswith("Banks must keep proof [OG-02-0001].")

def test_guardrail_leaves_other_answers_alone():
    for text in ["You have 60 days [REG-1005-0025].", IDK, "WARNING: withdrawn in 2025 [OG-02-0001].",
                 "**WARNING:** withdrawn in 2025 [OG-02-0001]."]:
        assert add_missing_warning(text, CHUNKS) == text
