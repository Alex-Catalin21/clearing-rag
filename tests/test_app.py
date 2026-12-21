"""Runs the page without a browser or AWS."""

import importlib
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from clearing_rag.ask import REFUSAL, Answer
from clearing_rag.chunk import Chunk
from clearing_rag.store import Hit

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
APP = str(Path(__file__).parents[1] / "app.py")
ask_module = importlib.import_module("clearing_rag.ask")


def answer(question: str, refused: bool = False) -> Answer:
    chunk = Chunk(
        id="art_4.par_1",
        record_id="art_4.par_1",
        citation="Article 4(1)",
        title="Clearing obligation",
        division="TITLE II",
        part=1,
        parts=1,
        text="EMIR Article 4(1): Clearing obligation\nCounterparties shall clear.",
        source="test",
    )
    return Answer(
        question=question,
        refused=refused,
        text=REFUSAL if refused else "They must clear [Article 4(1)].",
        citations=[] if refused else ["Article 4(1)"],
        invalid_citations=[],
        hits=[Hit(chunk=chunk, similarity=0.79)],
        model_id="test-model",
        input_tokens=100,
        output_tokens=10,
        latency_ms=300,
        stop_reason="end_turn",
    )


def submit(question: str):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.text_input(key="question").input(question)
    return app.button[0].click().run()


def test_answer_shows_its_source(monkeypatch):
    monkeypatch.setattr(ask_module, "ask", answer)
    app = submit("Who must clear?")
    assert not app.exception
    assert "They must clear [Article 4(1)]." in [m.value for m in app.markdown]
    assert app.expander[0].label == "✅ Article 4(1): Clearing obligation"
    assert app.code[0].value == "Counterparties shall clear."


def test_refusal_is_shown_as_a_warning(monkeypatch):
    monkeypatch.setattr(ask_module, "ask", lambda q: answer(q, refused=True))
    app = submit("What is the capital of France?")
    assert app.warning[0].value == REFUSAL
    assert app.expander[0].label == "Article 4(1): Clearing obligation"


def test_example_button_asks_its_question(monkeypatch):
    asked = []
    monkeypatch.setattr(ask_module, "ask", lambda q: asked.append(q) or answer(q))
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert asked == []
    app.button[1].click().run()
    assert asked == ["Which counterparties must clear OTC derivatives under EMIR?"]


def test_throttling_gives_a_clear_message(monkeypatch):
    def throttled(question):
        raise ClientError({"Error": {"Code": "ThrottlingException"}}, "InvokeModel")

    monkeypatch.setattr(ask_module, "ask", throttled)
    app = submit("Who must clear?")
    assert "Wait a minute" in app.error[0].value
