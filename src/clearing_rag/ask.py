"""Answer a question from the regulation, with article citations.

The model cites sources by number, e.g. [2]. The code turns numbers into article names, so
a citation always points to text that was retrieved. A number that matches no source is
removed from the answer and reported in `invalid_citations`.

It refuses in two cases: the model says the sources don't contain the answer, or it answers
without a single valid citation.
"""

import re

from pydantic import BaseModel

from clearing_rag.config import aws_client, get_settings
from clearing_rag.store import Hit, search

TOP_K = 5
MAX_TOKENS = 700
MARKER = re.compile(r"\s*\[(?:sources? )?(\d+(?:\s*,\s*\d+)*)\]", re.IGNORECASE)

NOT_FOUND = "NOT_FOUND"
REFUSAL = "I can't answer that from the EMIR text I found."

SYSTEM = f"""You answer questions about EMIR, Regulation (EU) No 648/2012.

First decide whether the numbered sources in the user message state the answer. Sources \
that only mention the topic, or use a term without defining it, do not state the answer. \
Knowing the answer yourself does not count.

If the sources do not state the answer, reply with exactly {NOT_FOUND} and nothing else.

Otherwise answer, following these rules:
- Use only the sources. Do not use outside knowledge.
- After each statement, cite the source it comes from by number in square brackets, like [1] \
or [1, 3]. Every statement needs a citation.
- Keep the conditions, exceptions, thresholds and deadlines that matter for the question.
- Answer directly, in plain English, in at most 200 words. Do not write a list of sources."""


class Answer(BaseModel):
    question: str
    refused: bool
    text: str  # with article names as citations, e.g. "... [Article 4(1)]"
    citations: list[str]  # articles cited, in order of first use
    invalid_citations: list[int]  # source numbers the model made up
    hits: list[Hit]  # everything retrieved, best match first
    model_id: str
    input_tokens: int
    output_tokens: int
    latency_ms: int  # answer model only
    stop_reason: str


def build_prompt(question: str, hits: list[Hit]) -> str:
    sources = "\n\n".join(
        f'<source number="{n}">\n{hit.chunk.text}\n</source>' for n, hit in enumerate(hits, 1)
    )
    return f"{sources}\n\nQuestion: {question}"


def resolve_citations(text: str, hits: list[Hit]) -> tuple[str, list[str], list[int]]:
    """Replace source numbers with article names. Returns text, citations, invalid numbers."""
    cited: list[str] = []
    invalid: list[int] = []

    def replace(match: re.Match) -> str:
        names = []
        for n in map(int, match.group(1).split(",")):
            if 1 <= n <= len(hits):
                names.append(hits[n - 1].chunk.citation)
            else:
                invalid.append(n)
        names = list(dict.fromkeys(names))  # two parts of one paragraph give the same name
        cited.extend(names)
        return f" [{'; '.join(names)}]" if names else ""

    return MARKER.sub(replace, text).strip(), list(dict.fromkeys(cited)), invalid


def ask(question: str, top_k: int = TOP_K) -> Answer:
    model_id = get_settings().answer_model_id
    hits = search(question, top_k)
    resp = aws_client("bedrock-runtime").converse(
        modelId=model_id,
        system=[{"text": SYSTEM}],
        messages=[{"role": "user", "content": [{"text": build_prompt(question, hits)}]}],
        inferenceConfig={"maxTokens": MAX_TOKENS, "temperature": 0},
    )
    raw = "".join(block.get("text", "") for block in resp["output"]["message"]["content"])
    text, citations, invalid = resolve_citations(raw, hits)
    refused = NOT_FOUND in raw or not citations
    if refused:
        text, citations = REFUSAL, []
    return Answer(
        question=question,
        refused=refused,
        text=text,
        citations=citations,
        invalid_citations=invalid,
        hits=hits,
        model_id=model_id,
        input_tokens=resp["usage"]["inputTokens"],
        output_tokens=resp["usage"]["outputTokens"],
        latency_ms=resp["metrics"]["latencyMs"],
        stop_reason=resp["stopReason"],
    )
