"""Day 1 check: AWS credentials, region, and Bedrock model access.

Run:  python scripts/check_setup.py
Cost: one tiny embedding call and one short answer-model call (well under $0.01).
"""

import json
import sys

from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, ProfileNotFound

from clearing_rag.config import aws_session, get_settings

OK, FAIL = "[ OK ]", "[FAIL]"


def main() -> int:
    s = get_settings()
    print(f"profile={s.aws_profile}  region={s.aws_region}")
    failures = 0

    try:
        session = aws_session()
        ident = session.client("sts").get_caller_identity()
        print(f"{OK} credentials: {ident['Arn']}")
        if ident["Arn"].endswith(":root"):
            print("       warning: these are root credentials; use the IAM user instead")
    except (NoCredentialsError, ProfileNotFound, ClientError, BotoCoreError) as e:
        print(f"{FAIL} credentials: {e}")
        print("       run: aws configure --profile clearing-rag   (see SETUP.md step 4)")
        return 1

    bedrock = session.client("bedrock")
    runtime = session.client("bedrock-runtime")

    # What the account can see in this region
    try:
        profiles = bedrock.list_inference_profiles()["inferenceProfileSummaries"]
        eu = sorted(
            p["inferenceProfileId"] for p in profiles if p["inferenceProfileId"].startswith("eu.")
        )
        print(f"{OK} {len(eu)} EU inference profiles, e.g.:")
        for pid in [p for p in eu if "haiku" in p or "nova" in p][:8]:
            print(f"       {pid}")
    except ClientError as e:
        print(f"{FAIL} list inference profiles: {e}")
        failures += 1

    # Embedding model
    try:
        resp = runtime.invoke_model(
            modelId=s.embed_model_id,
            body=json.dumps(
                {"inputText": "central counterparty", "dimensions": s.embed_dimensions}
            ),
        )
        vec = json.loads(resp["body"].read())["embedding"]
        print(f"{OK} embeddings: {s.embed_model_id} -> {len(vec)} dims")
    except ClientError as e:
        print(f"{FAIL} embeddings ({s.embed_model_id}): {e}")
        failures += 1

    # Answer model
    try:
        resp = runtime.converse(
            modelId=s.answer_model_id,
            messages=[{"role": "user", "content": [{"text": "Reply with exactly: OK"}]}],
            inferenceConfig={"maxTokens": 10, "temperature": 0},
        )
        text = resp["output"]["message"]["content"][0]["text"].strip()
        u = resp["usage"]
        print(
            f"{OK} answer model: {s.answer_model_id} said {text!r} "
            f"({u['inputTokens']} in / {u['outputTokens']} out tokens)"
        )
    except ClientError as e:
        print(f"{FAIL} answer model ({s.answer_model_id}): {e}")
        failures += 1

    print(
        "\nAll checks passed." if not failures else f"\n{failures} check(s) failed; see SETUP.md."
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
