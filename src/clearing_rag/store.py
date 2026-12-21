"""Store and search chunks in Amazon S3 Vectors."""

from botocore.exceptions import ClientError
from pydantic import BaseModel

from clearing_rag.chunk import Chunk
from clearing_rag.config import aws_client, get_settings
from clearing_rag.embed import embed

BATCH = 100


class Hit(BaseModel):
    chunk: Chunk
    similarity: float  # cosine similarity: 1.0 means the same direction


def _target() -> dict[str, str]:
    s = get_settings()
    return {"vectorBucketName": s.vector_bucket, "indexName": s.vector_index}


def _create(operation, **kwargs) -> bool:
    """Run a create call. Returns False if the resource already exists."""
    try:
        operation(**kwargs)
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConflictException":
            return False
        raise


def ensure_index() -> bool:
    """Create the bucket and index if needed. Returns True if the index is new."""
    client = aws_client("s3vectors")
    _create(client.create_vector_bucket, vectorBucketName=get_settings().vector_bucket)
    return _create(
        client.create_index,
        **_target(),
        dataType="float32",
        dimension=get_settings().embed_dimensions,
        distanceMetric="cosine",
        # Filterable metadata is limited to 2 KB per vector, so the text can't be filterable.
        metadataConfiguration={"nonFilterableMetadataKeys": ["text"]},
    )


def put_chunks(chunks: list[Chunk], vectors: list[list[float]]) -> None:
    items = [
        {"key": c.id, "data": {"float32": v}, "metadata": c.model_dump(exclude={"id"})}
        for c, v in zip(chunks, vectors, strict=True)
    ]
    for i in range(0, len(items), BATCH):
        aws_client("s3vectors").put_vectors(**_target(), vectors=items[i : i + BATCH])


def stored_texts() -> dict[str, str]:
    """The text of every stored chunk, by chunk id."""
    paginator = aws_client("s3vectors").get_paginator("list_vectors")
    pages = paginator.paginate(**_target(), returnMetadata=True)
    return {v["key"]: v["metadata"]["text"] for page in pages for v in page["vectors"]}


def search(question: str, top_k: int = 5) -> list[Hit]:
    vector, _ = embed(question)
    resp = aws_client("s3vectors").query_vectors(
        **_target(),
        queryVector={"float32": vector},
        topK=top_k,
        returnMetadata=True,
        returnDistance=True,
    )
    return [
        Hit(chunk=Chunk(id=v["key"], **v["metadata"]), similarity=1 - v["distance"])
        for v in resp["vectors"]
    ]
