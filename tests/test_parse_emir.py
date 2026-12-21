"""Checks against the real EMIR file. Run scripts/ingest_emir.py once to download it."""

import re
from collections import Counter
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from clearing_rag.parse_emir import FORMULA, parse_emir

CELEX = "02012R0648-20250117"
RAW = Path(__file__).parents[1] / "data" / "raw" / f"emir_{CELEX}.html"
pytestmark = pytest.mark.skipif(not RAW.exists(), reason="EMIR not downloaded")


@pytest.fixture(scope="module")
def html():
    return RAW.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def records(html):
    return parse_emir(html, source=CELEX)


@pytest.fixture(scope="module")
def by_id(records):
    return {r.id: r for r in records}


def test_ids_are_unique(records):
    assert [i for i, n in Counter(r.id for r in records).items() if n > 1] == []


def test_no_article_or_annex_is_missing(records):
    articles = {r.number for r in records if r.kind == "article"}
    assert {str(n) for n in range(1, 92)} <= articles
    assert {"4a", "4b", "7a", "25q", "50d", "76a"} <= articles
    assert len(articles) == 137
    assert {r.number for r in records if r.kind == "annex"} == {"I", "II", "III", "IV"}


def test_every_numbered_paragraph_is_kept(html, records):
    expected = len(BeautifulSoup(html, "lxml").select("span.no-parag"))
    assert sum(r.kind == "article" and r.paragraph is not None for r in records) == expected


def test_no_words_are_lost(html, records):
    """Every word of the source bodies appears in the output, the same number of times."""
    soup = BeautifulSoup(html, "lxml")
    junk = (
        'p.modref, a[id^="src."], span.no-parag, p.title-article-norm, div.eli-title,'
        "p.title-annex-1, p.title-annex-2, p.title-gr-seq-level-1"
    )
    for el in soup.select(junk):
        el.decompose()
    source = " ".join(
        e.get_text() for e in soup.select('div.eli-subdivision[id^="art_"], div[id^="anx_"]')
    )
    output = "\n".join(r.text for r in records).replace(FORMULA, "")

    def words(text):
        return Counter(re.findall(r"[^\W\d_]{2,}", text))

    missing, extra = words(source) - words(output), words(output) - words(source)
    # Annex section labels ("II.") move from the text into the paragraph field.
    assert {w for w in missing if not re.fullmatch(r"[IVX]+", w)} == set()
    assert extra == Counter()


def test_known_paragraphs(by_id):
    scope = by_id["art_1.par_2"]
    assert scope.title == "Subject matter and scope"
    assert scope.text.startswith("This Regulation shall apply to CCPs and their clearing members")
    assert scope.citation == "Article 1(2)"
    clearing = by_id["art_4.par_1"]
    assert clearing.title == "Clearing obligation"
    assert clearing.text.startswith("Counterparties shall clear all OTC derivative contracts")
    assert "\n  (i) between two financial counterparties" in clearing.text
    # An unnumbered subparagraph stays with the paragraph above it.
    assert "shall not exceed EUR 200 000;" in by_id["art_65.par_2"].text
    assert "The obligation to clear all OTC derivative contracts shall not apply" in clearing.text


def test_editorial_marks_are_removed(records):
    for r in records:
        assert not re.search(r"[▼►◄]|—————|\(\s*\)", r.text), r.id
