"""Turn the consolidated EMIR HTML into clean records, one per paragraph.

The EU Publications Office marks up every article (`id="art_4a"`) and every paragraph
number (`span.no-parag`), so article and paragraph numbers come from the markup and are
never guessed from the text.
"""

import re
from typing import Literal

from bs4 import BeautifulSoup, NavigableString, Tag
from pydantic import BaseModel

BLOCKS = {"p", "div", "table"}
FORMULA = "[formula: see source]"


class Record(BaseModel):
    id: str  # "art_4.par_1", "art_2" (no numbered paragraphs), "anx_I.sec_II"
    kind: Literal["article", "annex"]
    number: str  # "4a" for articles, "I" for annexes
    title: str
    paragraph: str | None  # paragraph number, or section number in an annex
    division: str  # e.g. "TITLE II CLEARING, ... "
    text: str  # one line per subparagraph or list point, nested points indented
    source: str  # CELEX number of the consolidated version

    @property
    def citation(self) -> str:
        if self.kind == "annex":
            return f"Annex {self.number}" + (
                f", Section {self.paragraph}" if self.paragraph else ""
            )
        return f"Article {self.number}" + (f"({self.paragraph})" if self.paragraph else "")


def _squash(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r" ([;,.])(?= |$)", r"\1", text)  # gaps left by removed marks


def _clean(soup: BeautifulSoup) -> None:
    """Remove editorial marks that are not part of the law, in place."""
    for mark in soup.select("p.modref"):  # amendment arrows such as "▼M12"
        mark.decompose()
    for mark in soup.select("span.boldface"):  # the same arrows inside a sentence: "►M18 ... ◄"
        if re.fullmatch(r"\s*(►\w+|◄)\s*", mark.get_text()):
            mark.decompose()
    for ref in soup.select('a[id^="src."]'):  # footnote references: " (1)"
        before, after = ref.previous_sibling, ref.next_sibling
        if (
            isinstance(before, NavigableString)
            and isinstance(after, NavigableString)
            and before.rstrip().endswith("(")
            and after.lstrip().startswith(")")
        ):
            before.replace_with(before.rstrip()[:-1].rstrip())
            after.replace_with(after.lstrip()[1:])
        ref.decompose()
    for img in soup.find_all("img"):  # formulas exist only as pictures
        img.replace_with(f" {FORMULA} ")


def _lines(el: Tag, depth: int = 0) -> list[str]:
    """Render an element as text lines, keeping list labels and nesting."""
    pad = "  " * depth
    if el.name == "table":
        rows = (_squash(" ".join(c.get_text() for c in tr.find_all("td"))) for tr in el("tr"))
        return [pad + row for row in rows if row]
    if "grid-container" in el.get("class", []):
        label_el, body_el = el.find_all("div", recursive=False)
        label, body = _squash(label_el.get_text()), _lines(body_el, depth + 1)
        if not body:
            return []
        return [f"{pad}{label} {body[0].strip()}", *body[1:]]

    out: list[str] = []
    inline = ""
    for child in el.children:
        if isinstance(child, Tag) and child.name in BLOCKS:
            if _squash(inline):
                out.append(pad + _squash(inline))
            inline = ""
            out.extend(_lines(child, depth))
        elif isinstance(child, Tag):
            inline += child.get_text()
        elif type(child) is NavigableString:  # skips comments
            inline += child
    if _squash(inline):
        out.append(pad + _squash(inline))
    return out


def _division(el: Tag) -> str:
    """Titles and chapters that contain the article, outermost first."""
    parts = []
    for parent in el.find_parents("div", id=re.compile(r"^tis_")):
        heads = parent.find_all("p", class_=re.compile(r"^title-division-"), recursive=False)
        parts.append(" ".join(_squash(h.get_text()) for h in heads))
    return " > ".join(reversed(parts))


def _article(art: Tag, source: str) -> list[Record]:
    number = art["id"].removeprefix("art_")
    title = _squash(art.select_one("p.stitle-article-norm").get_text())
    groups: list[tuple[str | None, list[str]]] = [(None, [])]
    for child in art.find_all(recursive=False):
        classes = child.get("class", [])
        if "title-article-norm" in classes or "eli-title" in classes:
            continue
        label = child.find("span", class_="no-parag", recursive=False)
        if label:
            groups.append((_squash(label.get_text()).rstrip("."), []))
            label.extract()
        # Unnumbered blocks are further subparagraphs of the paragraph above them.
        groups[-1][1].extend(_lines(child))
    return [
        Record(
            id=art["id"] + (f".par_{par}" if par else ""),
            kind="article",
            number=number,
            title=title,
            paragraph=par,
            division=_division(art),
            text="\n".join(lines),
            source=source,
        )
        for par, lines in groups
        if lines
    ]


def _annex(anx: Tag, source: str) -> list[Record]:
    number = anx["id"].removeprefix("anx_")
    title = _squash(anx.select_one("p.title-gr-seq-level-1, p.title-annex-2").get_text())
    groups: list[tuple[str | None, list[str]]] = [(None, [])]
    for child in anx.find_all(recursive=False):
        if any(c.startswith("title-") for c in child.get("class", [])):
            continue
        if "grid-container" in child.get("class", []):
            label_el, body_el = child.find_all("div", recursive=False)
            groups.append((_squash(label_el.get_text()).strip(".()"), _lines(body_el)))
        else:
            groups[-1][1].extend(_lines(child))
    return [
        Record(
            id=anx["id"] + (f".sec_{sec}" if sec else ""),
            kind="annex",
            number=number,
            title=title,
            paragraph=sec,
            division=f"ANNEX {number}",
            text="\n".join(lines),
            source=source,
        )
        for sec, lines in groups
        if lines
    ]


def parse_emir(html: str, source: str) -> list[Record]:
    soup = BeautifulSoup(html, "lxml")
    _clean(soup)
    records: list[Record] = []
    for art in soup.select('div.eli-subdivision[id^="art_"]'):
        records.extend(_article(art, source))
    for anx in soup.select('div[id^="anx_"]'):
        records.extend(_annex(anx, source))
    return records
