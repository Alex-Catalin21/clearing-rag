"""Store tests with a fake client, so they need no AWS access."""

import pytest
from botocore.exceptions import ClientError

from clearing_rag import store
from clearing_rag.chunk import Chunk
from clearing_rag.config import Settings


def chunk(n: int) -> Chunk:
    return Chunk(
        id=f"art_{n}",
        record_id=f"art_{n}",
        citation=f"Article {n}",
        title="Title",
        division="TITLE I",
        part=1,
        parts=1,
        text="Text",
        source="test",
    )


class FakeClient:
    def __init__(self):
        self.batches = []

    def put_vectors(self, vectors, **_):
        self.batches.append(vectors)

    def query_vectors(self, topK, **_):
        items = [v for batch in self.batches for v in batch][:topK]
        return {
            "vectors": [
                {"key": v["key"], "metadata": v["metadata"], "distance": 0.25} for v in items
            ]
        }


@pytest.fixture
def client(monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr(store, "aws_client", lambda service: fake)
    monkeypatch.setattr(store, "embed", lambda text: ([1.0], 1))
    return fake


def test_chunks_are_sent_in_batches_and_come_back_intact(client):
    chunks = [chunk(n) for n in range(250)]
    store.put_chunks(chunks, [[1.0]] * 250)
    assert [len(b) for b in client.batches] == [100, 100, 50]
    hits = store.search("question", top_k=3)
    assert [h.chunk for h in hits] == chunks[:3]
    assert hits[0].similarity == 0.75


def test_create_ignores_only_already_exists():
    def failing(code):
        def operation():
            raise ClientError({"Error": {"Code": code}}, "CreateIndex")

        return operation

    assert store._create(failing("ConflictException")) is False
    with pytest.raises(ClientError):
        store._create(failing("AccessDeniedException"))


def test_each_dimension_gets_its_own_index():
    assert Settings(embed_dimensions=512).vector_index == "emir-par300-d512"
