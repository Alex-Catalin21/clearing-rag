"""Tests for prompt building and citations, with a fake model."""

import importlib

import pytest

from clearing_rag.chunk import Chunk
from clearing_rag.store import Hit

ask_module = importlib.import_module("clearing_rag.ask")


def hit(citation: str) -> Hit:
    chunk = Chunk(
        id=citation,
        record_id=citation,
        citation=citation,
        title="Title",
        division="TITLE II",
        part=1,
        parts=1,
        text=f"Text of {citation}",
        source="test",
    )
    return Hit(chunk=chunk, similarity=0.7)


HITS = [hit("Article 4(1)"), hit("Article 10(1)"), hit("Article 4(1)")]


@pytest.mark.parametrize(
    ("raw", "text", "citations", "invalid"),
    [
        ("Clear it [1].", "Clear it [Article 4(1)].", ["Article 4(1)"], []),
        (
            "Both [1, 2].",
            "Both [Article 4(1); Article 10(1)].",
            ["Article 4(1)", "Article 10(1)"],
            [],
        ),
        ("Same paragraph [1,3].", "Same paragraph [Article 4(1)].", ["Article 4(1)"], []),
        ("As said [Source 2].", "As said [Article 10(1)].", ["Article 10(1)"], []),
        ("Made up [9].", "Made up.", [], [9]),
        ("Half right [2, 9].", "Half right [Article 10(1)].", ["Article 10(1)"], [9]),
        ("No citation.", "No citation.", [], []),
    ],
)
def test_citations_only_point_to_retrieved_articles(raw, text, citations, invalid):
    assert ask_module.resolve_citations(raw, HITS) == (text, citations, invalid)


def test_ask_sends_the_sources_and_returns_a_cited_answer(monkeypatch):
    sent = {}

    class FakeClient:
        def converse(self, **kwargs):
            sent.update(kwargs)
            return {
                "output": {"message": {"content": [{"text": "They must clear [2]."}]}},
                "usage": {"inputTokens": 100, "outputTokens": 10},
                "metrics": {"latencyMs": 300},
                "stopReason": "end_turn",
            }

    monkeypatch.setattr(ask_module, "search", lambda question, top_k: HITS[:top_k])
    monkeypatch.setattr(ask_module, "aws_client", lambda service: FakeClient())
    answer = ask_module.ask("Who must clear?", top_k=2)

    prompt = sent["messages"][0]["content"][0]["text"]
    assert '<source number="2">\nText of Article 10(1)\n</source>' in prompt
    assert prompt.endswith("Question: Who must clear?")
    assert answer.text == "They must clear [Article 10(1)]."
    assert answer.citations == ["Article 10(1)"]
    assert len(answer.hits) == 2
