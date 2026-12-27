import csv, json

ORIGINAL_TEST = ["Q001", "Q004", "Q005", "Q012", "Q016", "Q019", "Q020", "Q022",
                 "Q028", "Q029", "Q035", "Q038", "Q040", "Q042", "Q049", "Q050"]

def load_questions():
    with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def load_split():
    return json.load(open("data/eval/split.json"))

def test_unique_questions():
    qids = [r["qid"] for r in load_questions()]
    assert len(qids) >= 75
    assert len(set(qids)) == len(qids)

def test_expected_chunks_exist_in_corpus():
    ids = {json.loads(l)["chunk_id"] for l in open("data/corpus.jsonl", encoding="utf-8")}
    for r in load_questions():
        if r["expected_chunk_ids"] != "NONE":
            for cid in r["expected_chunk_ids"].split(";"):
                assert cid in ids, f"{r['qid']}: {cid} not in corpus"

def test_split_covers_all_without_overlap():
    s = load_split()
    dev, test, new = set(s["dev"]), set(s["test"]), set(s.get("test_new", []))
    assert not dev & test and not dev & new and not test & new
    assert dev | test | new == {r["qid"] for r in load_questions()}

def test_original_test_split_is_locked():
    assert set(ORIGINAL_TEST) <= set(load_split()["test"])

def test_no_answer_rows_have_no_chunks():
    for r in load_questions():
        if r["category"] == "no_answer":
            assert r["expected_chunk_ids"] == "NONE", r["qid"]

def test_traps_have_expected_warning():
    for r in load_questions():
        if r["category"] == "trap":
            assert r["expected_warning"].strip(), r["qid"]