from clearing_rag.config import Settings


def test_defaults_point_at_frankfurt_and_titan_v2():
    s = Settings()
    assert s.aws_region == "eu-central-1"
    assert s.embed_model_id == "amazon.titan-embed-text-v2:0"
    assert s.embed_dimensions in (256, 512, 1024)
