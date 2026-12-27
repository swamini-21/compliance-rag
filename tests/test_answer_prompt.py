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

PARTLY = make_chunk("current", text="Old rule stays. A late fee may not exceed $8. Another old rule.",
                    not_in_effect=[{"rule": "CU-25", "title": "2024 credit card late fee rule",
                                    "status": "vacated", "status_date": "2025-04-15",
                                    "sentences": ["A late fee may not exceed $8."]}])

def test_partly_dead_source_marks_only_the_dead_sentence():
    s = format_source(PARTLY)
    assert "status: current, except passages marked NOT IN EFFECT" in s
    assert "<<NOT IN EFFECT (vacated on 2025-04-15, added by the 2024 credit card late fee rule): " \
           "A late fee may not exceed $8.>>" in s
    assert s.count("NOT IN EFFECT (") == 1
    assert "Old rule stays." in s and "Another old rule." in s

def test_prompt_explains_not_in_effect_markers():
    assert "NOT IN EFFECT" in SYSTEM

def test_changed_sentence_shows_the_wording_before_the_rule():
    c = make_chunk("current", text="Fee up to $43 applies.",
                   not_in_effect=[{"rule": "CU-25", "title": "2024 credit card late fee rule",
                                   "status": "vacated", "status_date": "2025-04-15",
                                   "sentences": ["Fee up to $43 applies."],
                                   "replaces": ["Fee up to $41 applies."]}])
    s = format_source(c)
    assert "Fee up to $43 applies.>> [WORDING BEFORE THAT RULE: Fee up to $41 applies.]" in s
