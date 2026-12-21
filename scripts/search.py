"""Show the chunks that best match a question.

Run:  python scripts/search.py "Which counterparties must clear OTC derivatives?"
"""

import argparse

from clearing_rag.store import search


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("-k", "--top-k", type=int, default=5)
    args = parser.parse_args()
    for hit in search(args.question, args.top_k):
        c = hit.chunk
        part = f" (part {c.part}/{c.parts})" if c.parts > 1 else ""
        print(f"{hit.similarity:.3f}  {c.citation}{part}: {c.title}")
        print(f"       {c.text.split(chr(10))[1][:110]}")


if __name__ == "__main__":
    main()
