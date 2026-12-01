"""The cited-answers probe: did the agent search, and did it say a document id?"""

from tools import cited_answers


def test_classify_reads_the_tool_calls_and_the_spoken_text():
    spoken = "According to MAN-1.1, check the suction pressure gauge first."
    assert cited_answers.classify(["search_knowledge"], spoken) == {"searched": True, "cited": True}
    assert cited_answers.classify([], spoken) == {"searched": False, "cited": True}  # cited without searching
    assert cited_answers.classify(["search_knowledge"], "Check the gauge first.") == {"searched": True, "cited": False}


def test_classify_accepts_each_document_id_style_and_ignores_look_alikes():
    for text in ("see TKT-1001", "runbook RB-01 says", "manual page man-1.4"):
        assert cited_answers.classify([], text)["cited"] is True, text
    for text in ("a man 2 was there", "rb", "ticket 10", ""):
        assert cited_answers.classify([], text)["cited"] is False, text


def test_summarize_counts_each_outcome_separately():
    rows = [
        {"searched": True, "cited": True},
        {"searched": True, "cited": False},
        {"searched": False, "cited": False},
        {"searched": False, "cited": False},
    ]
    assert cited_answers.summarize(rows) == {"n": 4, "searched": 2, "cited": 1, "searched_and_cited": 1}


def test_ids_spoken_in_words_are_found():
    # Seen in the first run: the model says the id the way a person would read it aloud.
    for text in ("According to document MAN dash one point one, check the gauge", "MAN one point three says", "According to RB-zero-one, do not restart"):
        assert cited_answers.classify([], text)["cited"] is True, text
    assert cited_answers.classify([], "a man and one more point")["cited"] is False
