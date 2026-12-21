"""Split paragraph records into chunks for embedding.

One chunk per paragraph. A paragraph over the word limit is split between lines (list points
or subparagraphs), never inside one. Each later piece starts by repeating the lines it depends
on, e.g. "(a) they have been concluded in one of the following ways:", so that a point such as
"(iii) between two non-financial counterparties" still makes sense on its own.
"""

import re

from pydantic import BaseModel

from clearing_rag.parse_emir import Record

MAX_WORDS = 300
LABEL = re.compile(r"\s*(\([0-9a-z]+\)|—) ")


class Chunk(BaseModel):
    id: str  # record id, plus ".part_2" when a paragraph is split
    record_id: str
    citation: str
    title: str
    division: str
    part: int
    parts: int
    text: str  # what gets embedded and shown to the answer model
    source: str


def _words(lines: list[str]) -> int:
    return sum(len(line.split()) for line in lines)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def lead_in(lines: list[str], i: int) -> list[str]:
    """The earlier lines that line i depends on, outermost first."""
    context: list[str] = []
    current = lines[i]
    for prev in reversed(lines[:i]):
        is_parent = _indent(prev) < _indent(current)
        # A list point also depends on the sentence that opens its list.
        opens_list = (
            _indent(prev) == _indent(current) and LABEL.match(current) and not LABEL.match(prev)
        )
        if is_parent or opens_list:
            context.insert(0, prev)
            current = prev
    return context


def split_lines(lines: list[str], max_words: int = MAX_WORDS) -> list[list[str]]:
    pieces: list[list[str]] = [[]]
    for i, line in enumerate(lines):
        if pieces[-1] and _words([*pieces[-1], line]) > max_words:
            context = lead_in(lines, i)
            while context and _words([*context, line]) > max_words:
                context.remove(max(context, key=lambda c: len(c.split())))
            pieces.append(context)
        pieces[-1].append(line)
    return pieces


def chunk_records(records: list[Record], max_words: int = MAX_WORDS) -> list[Chunk]:
    chunks = []
    for r in records:
        pieces = split_lines(r.text.split("\n"), max_words)
        for n, piece in enumerate(pieces, start=1):
            chunks.append(
                Chunk(
                    id=r.id + (f".part_{n}" if len(pieces) > 1 else ""),
                    record_id=r.id,
                    citation=r.citation,
                    title=r.title,
                    division=r.division,
                    part=n,
                    parts=len(pieces),
                    text=f"EMIR {r.citation}: {r.title}\n" + "\n".join(piece),
                    source=r.source,
                )
            )
    return chunks
