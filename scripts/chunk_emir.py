"""Split the EMIR records into chunks. Run scripts/ingest_emir.py first.

Run:  python scripts/chunk_emir.py [--max-words 300]
"""

import argparse
from pathlib import Path

from clearing_rag.chunk import MAX_WORDS, chunk_records
from clearing_rag.parse_emir import Record

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-words", type=int, default=MAX_WORDS)
    args = parser.parse_args()

    lines = (DATA / "emir_paragraphs.jsonl").read_text(encoding="utf-8").splitlines()
    records = [Record.model_validate_json(line) for line in lines]
    chunks = chunk_records(records, args.max_words)
    with (DATA / "emir_chunks.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for c in chunks:
            f.write(c.model_dump_json() + "\n")

    sizes = sorted(len(c.text.split()) for c in chunks)
    split = sum(c.part == 1 and c.parts > 1 for c in chunks)
    print(f"{len(records)} records -> {len(chunks)} chunks ({split} paragraphs were split)")
    print(f"words per chunk: median {sizes[len(sizes) // 2]}, max {sizes[-1]}, total {sum(sizes)}")


if __name__ == "__main__":
    main()
