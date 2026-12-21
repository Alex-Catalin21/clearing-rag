"""Embed the chunks and load them into S3 Vectors. Run scripts/chunk_emir.py first.

Run:  python scripts/load_index.py
New AWS accounts have a low embedding rate limit, so this saves as it goes. If it stops,
run it again: chunks that are already stored are skipped.
"""

import sys
import time
from pathlib import Path

from clearing_rag.chunk import Chunk
from clearing_rag.config import get_settings
from clearing_rag.embed import embed_many
from clearing_rag.store import ensure_index, put_chunks, stored_texts

CHUNKS = Path(__file__).resolve().parents[1] / "data" / "processed" / "emir_chunks.jsonl"
SAVE_EVERY = 25


def main() -> int:
    s = get_settings()
    lines = CHUNKS.read_text(encoding="utf-8").splitlines()
    chunks = [Chunk.model_validate_json(line) for line in lines]
    ids = {c.id for c in chunks}

    new = ensure_index()
    print(f"{s.vector_bucket}/{s.vector_index}: {'created' if new else 'already exists'}")
    # Leftovers from a different chunking would silently pollute the search results.
    stored = stored_texts()
    if leftovers := stored.keys() - ids:
        print(f"This index holds {len(leftovers)} vectors that are not in {CHUNKS.name}.")
        print("Set a new CORPUS_NAME in .env so this chunking gets its own index.")
        return 1

    todo = [c for c in chunks if stored.get(c.id) != c.text]
    print(f"{len(chunks) - len(todo)} already stored, {len(todo)} to embed", flush=True)
    start, total_tokens = time.time(), 0
    for i in range(0, len(todo), SAVE_EVERY):
        batch = todo[i : i + SAVE_EVERY]
        vectors, tokens = embed_many([c.text for c in batch])
        put_chunks(batch, vectors)
        total_tokens += tokens
        done, minutes = i + len(batch), (time.time() - start) / 60
        print(f"{done}/{len(todo)}  {total_tokens:,} tokens  {minutes:.1f} min", flush=True)

    missing = ids - stored_texts().keys()
    print(f"stored {len(ids) - len(missing)} of {len(ids)} chunks")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
