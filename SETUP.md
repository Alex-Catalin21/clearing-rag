# Setup (day 1, step 1)

The AWS steps are done in the console by you; the local steps are already scaffolded.
Region for everything: **eu-central-1 (Frankfurt)**.

## 1. AWS account
- [ ] Create or sign in to an AWS account at https://console.aws.amazon.com
- [ ] Turn on MFA for the root user (IAM → Security credentials). Don't use root after this.

## 2. Budget alert ($10)
- [ ] Billing and Cost Management → Budgets → Create budget → *Use a template* → **Monthly cost budget**
- [ ] Amount: `10` USD, email: yours. AWS emails at 85% and 100% actual, and when forecast exceeds 100%.
- [ ] Optional: also enable *Free Tier usage alerts* under Billing preferences.

## 3. IAM user for this project
- [ ] IAM → Users → Create user `clearing-rag-dev` (no console access needed)
- [ ] Attach policies directly (fine for a personal project; tighten later and mention it in DECISIONS.md):
  - `AmazonBedrockFullAccess`
  - `AmazonS3FullAccess` (ordinary S3, for the request logs; it does **not** cover S3 Vectors)
- [ ] Add S3 Vectors access: Permissions → Add permissions → Create inline policy → JSON, name it `clearing-rag-s3vectors`. It only allows vector buckets whose name starts with `clearing-rag`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3vectors:ListVectorBuckets",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "s3vectors:*",
      "Resource": "arn:aws:s3vectors:eu-central-1:*:bucket/clearing-rag*"
    }
  ]
}
```

- [ ] Security credentials → Create access key → *Command Line Interface* → save the key pair somewhere safe (password manager). Never put it in the repo.

## 4. AWS CLI on this machine
- [ ] Install: `winget install Amazon.AWSCLI` (then open a new terminal)
- [ ] `aws configure --profile clearing-rag` → paste the key pair, region `eu-central-1`, output `json`
- [ ] `aws sts get-caller-identity --profile clearing-rag` should show `user/clearing-rag-dev`

## 5. Bedrock model access (eu-central-1)
- [ ] Bedrock console → switch region to Frankfurt → *Model catalog* / *Model access*
- [ ] Make sure these are usable:
  - Amazon **Titan Text Embeddings V2** (embeddings)
  - Amazon **Nova Lite** (default answer model) and/or Anthropic **Claude Haiku** (Anthropic models ask for a one-time use-case form)
  - A stronger judge model for days 4–6 (e.g. Claude Sonnet), can wait
- [ ] Newer models in Frankfurt are called through **EU inference profiles** (IDs starting `eu.`). `check_setup.py` lists them.

## 6. Python environment
Run from the project folder (the one containing `pyproject.toml`), in any PowerShell terminal. No admin rights needed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,app]"
copy .env.example .env
```

## 7. Verify
```powershell
python scripts/check_setup.py
```
Done when all checks print `[ OK ]`. If the answer-model check fails with `AccessDeniedException`, model access isn't granted yet; if it fails with `ValidationException` about on-demand throughput, use the `eu.` inference-profile ID instead of the bare model ID.
