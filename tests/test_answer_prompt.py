from answer import format_source, SYSTEM, IDK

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