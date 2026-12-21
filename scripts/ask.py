"""Ask a question about EMIR.

Run:  python scripts/ask.py "Which counterparties must clear OTC derivatives under EMIR?"
"""

import argparse

from clearing_rag.ask import TOP_K, ask


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("-k", "--top-k", type=int, default=TOP_K)
    args = parser.parse_args()

    a = ask(args.question, args.top_k)
    print(a.text)
    print(f"\nCited:     {', '.join(a.citations) or 'nothing'}")
    print("Retrieved: " + ", ".join(f"{h.chunk.citation} ({h.similarity:.2f})" for h in a.hits))
    if a.invalid_citations:
        print(f"Warning: the model cited sources that don't exist: {a.invalid_citations}")
    if a.stop_reason == "max_tokens":
        print("Warning: the answer was cut off at the length limit.")
    print(f"{a.model_id}: {a.input_tokens} in / {a.output_tokens} out tokens, {a.latency_ms} ms")


if __name__ == "__main__":
    main()
