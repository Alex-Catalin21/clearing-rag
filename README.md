# Clearing-regulation RAG assistant

Answers questions about EU clearing regulation (EMIR) with article citations, and refuses when the text it finds doesn't contain the answer. Built in plain Python on AWS Bedrock and S3 Vectors.

![A question about client segregation, answered with citations to Article 39](docs/demo.png)

> **Status:** the pipeline works end to end. The evaluation set, measured results and an agent with tools come next, so there are no quality numbers here yet.

## How it works

```mermaid
flowchart LR
    subgraph ingest["Ingestion (runs once)"]
        A[EMIR HTML<br/>EU Publications Office] --> B[Parser<br/>686 paragraph records]
        B --> C[Chunker<br/>747 chunks]
        C --> D[Titan Embeddings V2]
    end
    D --> E[(S3 Vectors)]
    subgraph answer["Every question"]
        Q[Question] --> F[Embed and find<br/>top 5 chunks]
        F --> G[Nova Lite]
        G --> H[Answer with citations<br/>or refusal]
    end
    E --> F
```

- **Parsing:** article and paragraph numbers come from the official HTML markup, not from guessing at the text. A test compares the words in the source with the output, so nothing is lost silently.
- **Chunking:** one chunk per paragraph, at most 300 words plus a header with the article number and title. Longer paragraphs are split between list points, and each piece repeats the lead-in lines it depends on. A point like "(iii) between two non-financial counterparties" means little without them.
- **Citations:** the model cites sources by number and the code turns the numbers into article names. A citation always points to text that was retrieved.
- **Refusals:** the assistant refuses if the model finds no answer in the sources, or if it answers without a valid citation.

## Run it

You need Python 3.11+ and an AWS account with Bedrock access. [SETUP.md](SETUP.md) covers the AWS side. The commands are for PowerShell, from the project folder:

```powershell
py -3 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -e ".[dev,app]"; copy .env.example .env
python scripts/check_setup.py
python scripts/ingest_emir.py; python scripts/chunk_emir.py; python scripts/load_index.py
streamlit run app.py
```

Loading the index took 12 minutes on a new AWS account, because of its embedding rate limit. If it stops, run `load_index.py` again and it continues where it left off.

From the command line:

```powershell
python scripts/ask.py "How long must a CCP keep its records?"   # answer with citations
python scripts/search.py "How long must a CCP keep its records?" # retrieval only
pytest                                                           # tests, no AWS needed
```

## Known limits

- **Definitions are hard to find.** All of Article 2's definitions share a few chunks, so "What is a CCP?" is refused even though EMIR defines the term. One chunk per definition is the first planned experiment.
- **A citation is not proof.** The code guarantees that a cited article was retrieved, not that it supports the claim. The evaluation will measure that.
- **Formulas are missing.** Three formulas in Articles 50a and 50d exist only as images in the source.
- **One regulation, one date.** It covers the consolidated EMIR text of 17 January 2025, without recitals or the delegated acts that set details such as clearing thresholds.

This is a portfolio project, not legal advice.

## Layout

```
app.py              Streamlit page
src/clearing_rag/   parsing, chunking, embedding, search, answering
scripts/            setup check, ingestion, command-line search and questions
tests/              pytest; the EMIR tests need the file from ingest_emir.py
```
