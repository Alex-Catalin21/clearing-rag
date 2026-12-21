"""Settings loaded from environment variables (and a local .env file)."""

import os
from functools import lru_cache

import boto3
from botocore.config import Config
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Settings(BaseModel):
    aws_profile: str | None = None
    aws_region: str = "eu-central-1"
    embed_model_id: str = "amazon.titan-embed-text-v2:0"
    embed_dimensions: int = 1024
    answer_model_id: str = "eu.amazon.nova-lite-v1:0"
    vector_bucket: str = "clearing-rag-vectors"
    corpus_name: str = "emir-par300"  # name the chunking, so each experiment gets its own index

    @property
    def vector_index(self) -> str:
        return f"{self.corpus_name}-d{self.embed_dimensions}"


@lru_cache
def get_settings() -> Settings:
    env = {
        "aws_profile": os.getenv("AWS_PROFILE"),
        "aws_region": os.getenv("AWS_REGION"),
        "embed_model_id": os.getenv("EMBED_MODEL_ID"),
        "embed_dimensions": os.getenv("EMBED_DIMENSIONS"),
        "answer_model_id": os.getenv("ANSWER_MODEL_ID"),
        "vector_bucket": os.getenv("VECTOR_BUCKET"),
        "corpus_name": os.getenv("CORPUS_NAME"),
    }
    return Settings(**{k: v for k, v in env.items() if v})


def aws_session() -> boto3.Session:
    s = get_settings()
    return boto3.Session(profile_name=s.aws_profile, region_name=s.aws_region)


@lru_cache
def aws_client(service: str):
    """A shared client that slows down and retries when AWS throttles us."""
    retries = Config(retries={"mode": "adaptive", "max_attempts": 10})
    return aws_session().client(service, config=retries)
