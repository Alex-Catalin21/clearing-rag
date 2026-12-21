"""Settings loaded from environment variables (and a local .env file)."""

import os
from functools import lru_cache

import boto3
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Settings(BaseModel):
    aws_profile: str | None = None
    aws_region: str = "eu-central-1"
    embed_model_id: str = "amazon.titan-embed-text-v2:0"
    embed_dimensions: int = 1024
    answer_model_id: str = "eu.amazon.nova-lite-v1:0"


@lru_cache
def get_settings() -> Settings:
    env = {
        "aws_profile": os.getenv("AWS_PROFILE"),
        "aws_region": os.getenv("AWS_REGION"),
        "embed_model_id": os.getenv("EMBED_MODEL_ID"),
        "embed_dimensions": os.getenv("EMBED_DIMENSIONS"),
        "answer_model_id": os.getenv("ANSWER_MODEL_ID"),
    }
    return Settings(**{k: v for k, v in env.items() if v})


def aws_session() -> boto3.Session:
    s = get_settings()
    return boto3.Session(profile_name=s.aws_profile, region_name=s.aws_region)
