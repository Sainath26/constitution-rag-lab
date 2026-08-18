# Inspector v0.1

A zero-service, local-first diagnostic recorder for small RAG experiments—not a lightweight Langfuse replacement.

Inspector is a lightweight, local trace recorder for retrieval-augmented generation (RAG) applications.

Its first home is `constitution-rag-lab`. After the trace contract has been tested on real requests, Inspector may be generalised, published separately, or integrated with EmbedProbe.

## Purpose

A plausible answer does not prove that retrieved evidence supported it. A RAG answer may fail because:

- The question lost its conversational context.
- The model input was truncated by its context window.
- The model ignored the supplied evidence.
- The model introduced unsupported claims.
- A generated citation did not support its associated claim.

The final answer alone cannot distinguish these cases.

Inspector records enough information to reconstruct one request and identify which pipeline stage failed.

Inspector v0.1 records what happened. It does not decide whether an answer is correct or grounded.

## Scope

One trace is recorded for every `/chat` request.

A trace captures:

- The original question.
- The contextualised retrieval query, when available.
- Ranked retrieval candidates and their metadata.
- Chunks selected for the final context.
- The exact messages and configuration sent to Ollama.
- The generated answer.
- Latency for each recorded stage.
- Completion, abstention or error information.

## Non-goals

Inspector v0.1 does not include:

- A Streamlit or web dashboard.
- Groundedness or faithfulness scoring.
- Automatic claim decomposition.
- LLM-as-judge evaluation.
- Ragas integration.
- PostgreSQL trace storage.
- Distributed tracing.
- Production monitoring or alerting.
- Prompt management.
- Authentication or multi-user support.
- OpenTelemetry export.
- EmbedProbe integration.
- Independent PyPI packaging.

These features should be considered only after the v0.1 trace contract has proved useful across real requests.

## Design principles

### Application-independent core

Inspector must not import or depend directly on:

- FastAPI.
- ChromaDB.
- Ollama.
- PostgreSQL.
- `main.py`.
- `vector_store.py`.
- `llm_client.py`.

Application code supplies Inspector with plain Python data.

The dependency direction is:

```text
RAG application → Inspector
```

It must not become:

```text
Inspector → RAG application
```

This boundary keeps future extraction into another repository or integration with EmbedProbe possible.

### Observation without behaviour changes

Adding Inspector must not change:

- Retrieval ranking.
- Context selection.
- Prompt construction.
- Model configuration.
- Generated answers.

Inspector observes the pipeline; it does not make pipeline decisions.

### Best-effort recording

A trace-writing failure must not cause the chat request itself to fail.

Inspector should emit a visible warning when recording fails, while allowing the application request and its normal error handling to continue.

### Versioned schema

Every trace must include `schema_version`.

Consumers must not infer the trace schema from the Inspector package version alone.

### Local-first storage

Inspector v0.1 uses newline-delimited JSON (JSONL).

Each physical line contains one complete trace that can be read independently.

## Package layout

```text
backend/inspector/
├── __init__.py   Public Inspector interface
├── models.py     Trace data structures
├── recorder.py   Trace lifecycle, timing and JSONL persistence
└── README.md     Contract and scope
```

Runtime traces are stored outside the package:

```text
backend/data/inspector/traces.jsonl
```

The runtime trace directory must be ignored by Git.

## Trace lifecycle

A normal request moves through these stages:

```text
Start request
    ↓
Record contextualisation
    ↓
Record retrieval candidates
    ↓
Record context selection
    ↓
Record model generation
    ↓
Mark completed or abstained
    ↓
Write one JSONL record
```

When a stage fails:

```text
Record failed stage
    ↓
Record safe error details
    ↓
Mark trace as failed
    ↓
Attempt to write trace
    ↓
Allow application error handling to continue
```

Not every request must contain every stage.

For example, an early controlled abstention may have no generation record.

## Trace contract

The top-level v0.1 trace has the following structure:

```json
{
  "schema_version": "0.1",
  "run_id": "uuid",
  "session_id": "uuid",
  "started_at": "UTC timestamp",
  "completed_at": "UTC timestamp",
  "status": "completed",
  "request": {},
  "contextualisation": {},
  "retrieval": {},
  "context_selection": {},
  "generation": {},
  "timings": {},
  "error": null
}
```

Supported status values are:

```text
completed
abstained
failed
```

## Request

The request stage records the original user input.

```json
{
  "original_question": "Explain it in more detail."
}
```

The original question must not be replaced by the rewritten retrieval query. Both values are required to explain conversational behaviour.

## Contextualisation

The contextualisation stage records how an ambiguous conversational question was converted into a standalone retrieval query.

```json
{
  "resolved_query": "Explain Article 15 in more detail.",
  "method": "article_carry_forward",
  "resolved_articles": ["15"]
}
```

This object may initially be empty because conversational retrieval has not yet been implemented.

Possible method values include:

```text
unchanged
explicit_article
article_carry_forward
llm_rewrite
```

`llm_rewrite` is a possible future method and is not required for v0.1.

## Retrieval

The retrieval stage records all ranked candidates returned by the retriever.

```json
{
  "method": "article_lookup",
  "top_k": 5,
  "threshold": 1.3,
  "latency_ms": 12.4,
  "candidates": [
    {
      "rank": 1,
      "chunk_id": "constitution-article-15-chunk-0",
      "article_number": "15",
      "distance": null,
      "text": "Stored chunk text",
      "metadata": {
        "source": "constitution.pdf",
        "part": "PART III",
        "part_title": "Fundamental Rights",
        "page_start": 8,
        "page_end": 9,
        "chunk_index": 0,
        "chunk_count": 2
      }
    }
  ]
}
```

Possible retrieval methods include:

```text
article_lookup
vector_search
```

`distance` is optional.

Exact Article metadata lookup does not produce a vector distance, so Inspector must not invent one.

Retrieval candidates must remain ranked and structured. Inspector must not attempt to reconstruct candidates by parsing an already joined context string.

## Context selection

Retrieval and context selection are separate stages.

A chunk may be retrieved as a candidate but not selected for the final model input.

```json
{
  "selected_chunk_ids": ["constitution-article-15-chunk-0"],
  "context_text": "Exact evidence sent in the system message",
  "context_character_count": 1420,
  "latency_ms": 0.7
}
```

This stage makes it possible to distinguish:

```text
The retriever failed to return the chunk
```

from:

```text
The retriever returned the chunk, but context selection discarded it
```

A reliable token count may be added later if a tokenizer compatible with the active model is available.

## Generation

The generation stage records the exact input and output of the model call.

```json
{
  "model": "qwen3:1.7b",
  "options": {
    "temperature": 0.1,
    "num_ctx": 1024
  },
  "messages": [],
  "answer": "Generated answer",
  "cited_source_ids": [],
  "latency_ms": 4832.6
}
```

`messages` must contain the exact model input, including:

- System instructions.
- Selected evidence.
- Conversation history.
- Current user message.

It must not contain a reconstructed approximation of the prompt.

## Timings

```json
{
  "contextualisation_ms": 0.2,
  "retrieval_ms": 12.4,
  "context_selection_ms": 0.7,
  "generation_ms": 4832.6,
  "total_ms": 4860.3
}
```

Durations should use a monotonic clock.

Wall-clock timestamps should use UTC.

## Errors

A failed trace records the stage in which the failure occurred.

```json
{
  "stage": "generation",
  "type": "ResponseError",
  "message": "Ollama request failed"
}
```

Durable traces must not include unrestricted stack traces because they may expose:

- Local filesystem paths.
- Credentials.
- Environment variables.
- Tokens.
- Sensitive user data.

Detailed stack traces may still be written to normal development logs where appropriate.

## Why JSONL?

Inspector v0.1 uses JSONL because it is:

- Append-friendly.
- Human-readable.
- Easy to process with Python.
- Resilient to one malformed record affecting an entire file.
- Straightforward to convert into JSON, CSV or a database.
- Suitable for later experiment analysis.

Each physical line must contain exactly one valid JSON object.

Pretty-printed, multi-line JSON must not be written to the JSONL trace file.

## Privacy and data handling

Traces may contain:

- Complete user questions.
- Conversation history.
- Retrieved text.
- Exact prompts.
- Generated answers.
- Local paths.
- Error messages.

User questions may contain personal or legally sensitive details even when the source corpus is public.

Therefore:

- Raw development traces must not be committed to Git.
- Credentials and authorisation headers must never be recorded.
- Environment secrets must never be recorded.
- Raw traces remain local by default.
- Traces selected for publication must be reviewed and anonymised.
- Synthetic grounding tests must use a separate test collection.
- Future remote exporters must require explicit configuration.

## Inspector and groundedness

Inspector does not prove groundedness.

It provides the inputs needed to audit groundedness.

A later evaluator may break an answer into factual claims and assign each claim one of:

```text
SUPPORTED
UNSUPPORTED
CONTRADICTED
```

The recorded retrieval candidates, selected context, exact model input, answer and cited source IDs make that evaluation reproducible.

A generated citation is not proof that the cited source supports the claim.

## Example diagnosis

Suppose the generated answer says that Article 15 provides employment reservation.

Inspector should make the following diagnoses possible:

| Trace evidence                                                   | Diagnosis                   |
| ---------------------------------------------------------------- | --------------------------- |
| Article 15 chunk contains no employment claim                    | Generation hallucination    |
| Article 16 was retrieved unnecessarily                           | Retrieval contamination     |
| Article 16 text appears inside an Article 15 chunk               | Chunking defect             |
| Correct Article 15 chunks were retrieved but not selected        | Context-selection defect    |
| Correct evidence was selected but absent from the final messages | Prompt-construction defect  |
| Correct evidence was sent but truncated by the context window    | Context-budget defect       |
| Evidence was insufficient and the model abstained                | Correct grounding behaviour |

## Definition of done

Inspector v0.1 is complete when:

- Every `/chat` request receives a unique `run_id`.
- Successful requests produce one valid JSONL record.
- Controlled abstentions produce one valid JSONL record.
- Failed requests record the failed stage and safe error information.
- Ranked retrieval candidates remain visible.
- Selected chunks are distinguishable from all candidates.
- Exact Ollama messages, options and output are recorded.
- Stage and total latencies are recorded.
- Trace-writing failure does not break chat.
- The trace path is configurable.
- Raw trace files are ignored by Git.
- Tests cover completed, abstained and failed traces.
- One Article 15 trace can identify whether an unsupported claim originated in chunking, retrieval, context selection, truncation or generation.

## Development order

1. Define and test the trace models.
2. Implement JSONL recording independently from FastAPI.
3. Capture the existing Article 15 baseline without changing retrieval.
4. Make retrieval return structured candidates.
5. Record selected context and exact model messages.
6. Add conversational query resolution.
7. Compare before-and-after traces for the same questions.
8. Add a visual interface only when manual JSONL inspection becomes inefficient.

## Possible future directions

Later versions may add:

- A read-only Streamlit trace viewer.
- Claim-level groundedness annotations.
- Human-review workflows.
- Ragas or other evaluation adapters.
- OpenTelemetry or OpenInference export.
- Pluggable JSONL, SQLite and PostgreSQL storage.
- Prompt and model comparison.
- Dataset and experiment identifiers.
- Trace export to EmbedProbe.
- A stable standalone package.

These are roadmap ideas, not commitments for Inspector v0.1.
