"""Text embeddings with Amazon Titan Text Embeddings V2."""

import json
from concurrent.futures import ThreadPoolExecutor

from clearing_rag.config import aws_client, get_settings


def embed(text: str) -> tuple[list[float], int]:
    """Return the embedding and the number of input tokens billed."""
    s = get_settings()
    body = {"inputText": text, "dimensions": s.embed_dimensions, "normalize": True}
    resp = aws_client("bedrock-runtime").invoke_model(
        modelId=s.embed_model_id, body=json.dumps(body)
    )
    out = json.loads(resp["body"].read())
    return out["embedding"], out["inputTextTokenCount"]


def embed_many(texts: list[str], workers: int = 2) -> tuple[list[list[float]], int]:
    """Embed texts in parallel (Titan takes one per call), keeping their order."""
    aws_client("bedrock-runtime")  # create the shared client before the threads start
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(embed, texts))
    return [vector for vector, _ in results], sum(tokens for _, tokens in results)
