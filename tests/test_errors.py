import json

from medmt.errors import Overlap, gate, part, question, read_answer, wilson


def test_overlap_is_by_share_of_the_shorter_sentence():
    taken = Overlap(["Take one tablet every day."])
    assert taken("Take one tablet every day with a full glass of water.")
    assert taken("take ONE tablet, every day")
    assert not taken("Store the bottle in a dry place.")


def test_one_document_stays_on_one_side():
    assert part("openfda:abc") == part("openfda:abc")
    assert {part(f"d{i}") for i in range(200)} == {"train", "check"}


def test_only_quoted_text_is_kept():
    answer = json.dumps(
        {
            "errors": [
                {"side": "translation", "text": "Tiêm Bắp", "level": "harmful"},
                {"side": "source", "text": "nowhere", "level": "harmful"},
                {"side": "translation", "text": "thuốc", "level": "minor"},
            ]
        }
    )
    got = read_answer(answer, "Inject under the skin.", "Tiêm bắp thuốc.")
    assert got["level"] == "harmful" and got["quoted"] == 3 and got["missing"] == 1
    assert got["spans"][0] == {"side": "translation", "start": 0, "end": 8, "level": "harmful"}
    assert read_answer('{"errors": []}', "a", "b")["level"] == "correct"
    assert read_answer("not json", "a", "b")["level"] is None
    assert read_answer('{"errors": [{"side": "both"}]}', "a", "b")["level"] is None
    # Whatever shape the model sends back, the answer is set aside and the run goes on.
    for bad in ('{"errors": [{"side": "source", "text": 5, "level": "minor"}]}', '{"errors": "all"}', '{"errors": [null]}', "[]", "null"):
        assert read_answer(bad, "a", "b")["level"] is None, bad


def test_words_quoted_twice_point_at_two_places():
    answer = json.dumps({"errors": [{"side": "translation", "text": "gan", "level": "harmful"}] * 3})
    got = read_answer(answer, "kidney and kidney", "gan và gan")
    assert [s["start"] for s in got["spans"]] == [0, 7, 0] and got["missing"] == 0


def test_the_question_holds_both_sentences():
    text = question("Uống 1 viên.", "Take 2 tablets.", "vi")
    assert "Vietnamese into English" in text and "Uống 1 viên." in text and "Take 2 tablets." in text


def test_gate_counts_only_pairs_the_readers_agree_on():
    first = {i: "harmful" for i in range(4)} | {i: "correct" for i in range(4, 24)} | {24: "minor", 25: "harmful"}
    second = first | {25: "correct"}
    labelled = {i: "harmful" for i in range(3)} | {3: "minor"} | {i: "correct" for i in range(4, 22)} | {22: "minor", 23: "harmful"}
    got = gate(first, second, labelled)
    assert (got["agreed"], got["harmful"], got["caught"], got["correct"], got["false_alarms"]) == (25, 4, 3, 20, 2)
    assert got["passed"]
    assert not gate(first, second, labelled | {21: "minor"})["passed"]
    assert not gate(first, second, {})["passed"]


def test_wilson_interval_holds_the_share():
    low, high = wilson(23, 30)
    assert low < 23 / 30 < high and 0.55 < low < 0.6
