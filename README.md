# Backend with local ChromaDB

A careful empirical study of retrieval behaviour under controlled conditions.

The Bedrock Knowledge Base has been replaced by an embedded, persistent Chroma
database. Chroma uses its default local `all-MiniLM-L6-v2` embedding model, so
there is no embedding API key or separate vector-database server.

## 1. Install

Python 3.11 is recommended.

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. Add and ingest PDFs

Put one or more text-based PDFs in `backend/documents`, then run:

```powershell
python ingest.py
```

The first run downloads the small `all-MiniLM-L6-v2` model. Chroma data is
stored in `backend/chroma_data`. Re-running the command updates each PDF's
chunks without creating duplicates.

Scanned/image-only PDFs need OCR first; `pypdf` cannot extract text from images.

### Chunking strategy

The ingestion script uses simple context-aware legal chunking for the Constitution:

- It extracts page text locally with `pypdf`.
- It removes obvious PDF noise such as page headers, page numbers, and amendment footnote lines.
- It tracks `PART ...` headings and Article starts such as `21.` and `21A.`.
- Each chunk includes parent context in the embedded text: source, page range, Part, Article number, and title/context.
- Short Articles stay as one chunk. Long Articles are split into overlapping word chunks within the same Article boundary.

This is better for the Constitution than fixed page or fixed word chunking because legal answers often depend on the Article boundary. A generic 250-word split can separate an Article number from its clauses, merge two Articles together, or make a precise question such as "What does Article 21 say?" retrieve nearby but wrong text. Article-aware chunks keep retrieval precise while still allowing long provisions to be split small enough for the local embedding model.

## 3. Configure the existing AWS services

Chroma replaces only the Bedrock Knowledge Base. The application still uses:

- Amazon Bedrock (`eu.amazon.nova-micro-v1:0`) to generate replies.
- DynamoDB table `chat-sessions` with partition key `session_id` (String).

Provide AWS credentials using your normal AWS profile or environment variables.
The credentials need `bedrock:InvokeModel` and DynamoDB read/write permissions
in `eu-north-1`.

## 4. Run

```powershell
uvicorn main:app --reload
```

The API is available at `http://127.0.0.1:8000`. Run the frontend separately
with `npm run dev` from the `frontend` directory.

Open `http://127.0.0.1:8000/` to verify `indexed_chunks` is greater than zero.

## Optional configuration

- `CHROMA_PATH`: Chroma storage directory.
- `CHROMA_COLLECTION`: collection name (default: `constitution`).

If you change the embedding model or chunking strategy, delete `chroma_data`
and ingest the PDFs again. Existing vectors are not automatically re-embedded.
