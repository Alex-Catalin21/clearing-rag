# Clearing-regulation RAG assistant

Answers questions about EU clearing regulation (EMIR) with article citations, refuses when the documents don't cover the question, and measures its own quality. Built on AWS Bedrock.

> Work in progress. See [SETUP.md](SETUP.md) to get it running.

## Layout
```
src/clearing_rag/   library code (config, ingestion, retrieval, agent)
scripts/            one-off commands (setup check, ingest, eval)
data/raw/           downloaded source documents (not committed)
data/processed/     chunks as JSON lines (not committed)
tests/              pytest
```

## Build the corpus
```powershell
.\.venv\Scripts\python scripts\ingest_emir.py   # download EMIR, write one record per paragraph
.\.venv\Scripts\python scripts\chunk_emir.py    # split into chunks of at most 300 words
.\.venv\Scripts\python scripts\load_index.py    # embed the chunks and load them into S3 Vectors
.\.venv\Scripts\python scripts\search.py "Which counterparties must clear OTC derivatives?"
```

## Ask a question
```powershell
.\.venv\Scripts\python scripts\ask.py "Which counterparties must clear OTC derivatives under EMIR?"
```
