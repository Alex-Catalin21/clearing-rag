"""Download EMIR (once) and write clean paragraph records as JSON lines.

Run:  python scripts/ingest_emir.py
"""

from pathlib import Path
from urllib.request import Request, urlopen

from clearing_rag.parse_emir import parse_emir

# Consolidated version in force from 17 Jan 2025. The next one applies from 30 Jan 2027.
CELEX = "02012R0648-20250117"
URL = f"http://publications.europa.eu/resource/celex/{CELEX}"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / f"emir_{CELEX}.html"
OUT = ROOT / "data" / "processed" / "emir_paragraphs.jsonl"


def main() -> None:
    if not RAW.exists():
        headers = {"Accept": "application/xhtml+xml", "Accept-Language": "eng"}
        with urlopen(Request(URL, headers=headers), timeout=90) as resp:
            RAW.write_bytes(resp.read())
        print(f"downloaded {RAW.name}")

    records = parse_emir(RAW.read_text(encoding="utf-8"), source=CELEX)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(r.model_dump_json() + "\n")

    articles = {r.number for r in records if r.kind == "article"}
    annexes = {r.number for r in records if r.kind == "annex"}
    print(f"{len(records)} records from {len(articles)} articles and {len(annexes)} annexes")
    print(f"written to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
