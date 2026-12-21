from pathlib import Path

import pytest

from clearing_rag.chunk import MAX_WORDS, chunk_records, split_lines
from clearing_rag.parse_emir import Record, parse_emir

CELEX = "02012R0648-20250117"
RAW = Path(__file__).parents[1] / "data" / "raw" / f"emir_{CELEX}.html"

LINES = [
    "Contracts shall meet these conditions:",
    "(a) they are concluded in one of these ways:",
    "  (i) between two banks;",
    "  (ii) between two funds;",
    "(b) they are recent.",
    "A closing subparagraph that stands alone.",
]


def record(text):
    return Record(
        id="art_4.par_1",
        kind="article",
        number="4",
        title="Clearing obligation",
        paragraph="1",
        division="TITLE II",
        text=text,
        source="test",
    )


def test_short_paragraph_is_one_chunk_with_a_header():
    (chunk,) = chunk_records([record("One sentence.")])
    assert chunk.id == "art_4.par_1"
    assert chunk.text == "EMIR Article 4(1): Clearing obligation\nOne sentence."


def test_split_pieces_repeat_the_lines_they_depend_on():
    pieces = split_lines(LINES, max_words=19)
    assert pieces == [
        LINES[:3],
        [LINES[0], LINES[1], LINES[3]],
        [LINES[0], LINES[4], LINES[5]],
    ]


def test_split_chunks_keep_the_citation_and_number_their_parts():
    chunks = chunk_records([record("\n".join(LINES))], max_words=19)
    assert [c.id for c in chunks] == [f"art_4.par_1.part_{n}" for n in (1, 2, 3)]
    assert {(c.citation, c.parts) for c in chunks} == {("Article 4(1)", 3)}


@pytest.mark.skipif(not RAW.exists(), reason="EMIR not downloaded")
def test_real_emir_is_fully_covered_within_the_limit():
    records = parse_emir(RAW.read_text(encoding="utf-8"), source=CELEX)
    chunks = chunk_records(records)
    assert len({c.id for c in chunks}) == len(chunks)
    bodies: dict[str, list[str]] = {}
    for c in chunks:
        body = c.text.split("\n")[1:]
        assert sum(len(line.split()) for line in body) <= MAX_WORDS, c.id
        bodies.setdefault(c.record_id, []).extend(body)
    for r in records:
        assert set(r.text.split("\n")) == set(bodies[r.id]), r.id
