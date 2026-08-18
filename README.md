# Constitution RAG Lab

A controlled empirical study of retrieval behaviour in a Retrieval-Augmented Generation system built around the Constitution of India.

The project compares two retrieval approaches under shared experimental conditions:

1. Semantic retrieval using ChromaDB.
2. Graph-augmented retrieval using semantic seeds and Neo4j relationships.

The goal is to measure when graph augmentation improves retrieval, when it introduces irrelevant context, and what additional latency and complexity it costs.

> This is an experimental research project, not a source of legal advice.

## Research question

The primary research question is:

> Does graph-augmented retrieval improve retrieval quality over semantic retrieval for constitutional questions when the corpus, chunking, embedding model, generator, evaluation dataset, and context budget are controlled?

Supporting questions include:

1. Which question categories benefit most from graph expansion?
2. Does graph expansion improve coverage for cross-Article and thematic questions?
3. Does it reduce precision by introducing related but unnecessary Articles?
4. What latency and implementation complexity does graph augmentation add?
5. Where do failures originate: parsing, retrieval, context selection, or generation?
6. Can retrieval improvements be distinguished from improvements caused by prompting or generation?

The initial evaluation will be a small, manually reviewed pilot study. Its conclusions will therefore be bounded to the selected corpus, models, retrieval configuration, and evaluation questions.

## Experimental design

Both retrieval approaches will be tested using the same:

- Constitution source document
- Article-aware chunks and chunk identifiers
- Embedding model
- Question dataset
- Expected Article annotations
- Context-size constraints
- Local language model
- Generation prompt
- Evaluation metrics

The semantic baseline retrieves chunks from ChromaDB.

The graph-augmented approach will first retrieve semantic seed Articles and then expand through structural or explicit Article relationships stored in Neo4j. Both retrievers will return the same result schema so they can be evaluated by the same runner.

The current application also contains an exact Article lookup path for questions that explicitly name an Article. This is useful product behaviour, but it can confound a semantic-retrieval benchmark. Exact lookup and semantic retrieval will therefore be identified separately during evaluation rather than allowing exact lookup to inflate semantic baseline results.

## Evaluation dataset

The first version of the dataset will contain approximately 15–20 manually reviewed questions across five categories:

- Direct Article lookup
- Paraphrased questions
- Cross-Article questions
- Broad thematic questions
- Unanswerable questions

Each item will include:

- A stable question ID
- Question category
- Question text
- Expected Article or Articles
- Whether the system should abstain
- Reviewer notes where necessary

The dataset will be stored as version-controlled JSON in this repository. External evaluation tools may receive a synchronised copy, but the repository version will remain the source of truth.

## Metrics

The initial study will prioritise deterministic retrieval metrics:

- Recall@1, Recall@3, and Recall@5
- Mean Reciprocal Rank
- Article coverage
- Precision@K
- Retrieval latency
- Error rate

End-to-end analysis will additionally examine:

- Citation precision
- Citation recall
- Unsupported citations
- Abstention accuracy
- Total response latency

Results will be reported overall and by question category. No conclusion about graph retrieval will be made until both retrievers have been tested against the same version of the dataset.

## Traceability

Before running experiments, the RAG pipeline will be made trace-friendly.

Each request should expose three distinct stages:

1. Retrieval — every ranked candidate returned by the retriever.
2. Context selection — which candidates were accepted and sent to the model.
3. Generation — the exact model input, configuration, and generated answer.

This distinction is important. A relevant Article may be retrieved successfully but removed during context selection, or it may reach the model without being used correctly. Treating all three cases as a generic “RAG failure” would produce weak analysis.

LangSmith is planned for experiment tracing and inspection. A separate local Inspector prototype exists in the repository, but its development is currently parked to prevent observability work from becoming a second product.

## Current status

### Completed

- Local FastAPI backend
- React chat interface
- PostgreSQL conversation storage
- Local generation through Ollama
- Persistent ChromaDB vector storage
- Article-aware parsing and chunking
- Part, Article, page, and chunk metadata
- Exact Article lookup for explicitly named Articles
- Semantic vector fallback for other questions
- Initial local Inspector trace schema and recorder prototype

### In progress

- Separating retrieval, context selection, and generation boundaries
- Preserving structured ranked retrieval results
- Making the pipeline suitable for LangSmith tracing
- Defining a reproducible trace contract

### Not yet completed

- Golden evaluation dataset
- Semantic baseline experiment
- LangSmith experiment runner
- Neo4j constitutional graph
- Graph-augmented retriever
- Comparative benchmark
- Regression test suite
- Final research report and blog post

No semantic-versus-graph result is claimed yet.

## Research plan

### Phase 1 — Trace-friendly pipeline

- Preserve ranked candidates and their metadata.
- Separate retrieval from context selection.
- Record retrieval strategy and configuration.
- Record model input, output, and latency.
- Distinguish completed, abstained, and failed runs.
- Verify tracing does not change application behaviour.

### Phase 2 — Semantic baseline

- Create the reviewed evaluation dataset.
- Run every question through semantic retrieval.
- Calculate retrieval metrics.
- Record latency and failure cases.
- Save versioned JSON and CSV results.

### Phase 3 — Graph model

- Represent Documents, Parts, Articles, and Clauses in Neo4j.
- Add structural and explicit Article-reference relationships.
- Link Neo4j nodes to existing Chroma chunk IDs.
- Prevent duplicate nodes and relationships.

### Phase 4 — Graph-augmented retrieval

- Retrieve semantic seed Articles.
- Expand through selected graph relationships.
- Control traversal depth and context size.
- Return the same candidate schema as the semantic retriever.

### Phase 5 — Controlled comparison

- Run both retrievers on the same dataset version.
- Compare quality, coverage, latency, and errors.
- Analyse results by question category.
- Identify cases where graph expansion helps.
- Identify cases where it adds contamination without improving retrieval.

### Phase 6 — Validation and reporting

- Add focused unit and regression tests.
- Document experimental configuration.
- Publish benchmark tables and failure examples.
- Write a blog post based on measured results rather than expected results.

## Current architecture

```text
Constitution of India
        |
        v
Article-aware parser and chunker
        |
        v
Stable chunks and metadata
        |
        +----------------------------+
        |                            |
        v                            v
ChromaDB                         Neo4j
Semantic index                  Constitutional structure
        |                       and relationships
        v                            |
Semantic candidates                 |
        |                            |
        +------ graph expansion -----+
                      |
                      v
               Context selection
                      |
                      v
                 Local LLM
                   Ollama
                      |
                      v
          Answer, citations and traces
```

## Technology

- Python
- FastAPI
- ChromaDB
- Neo4j
- Ollama
- PostgreSQL
- LangSmith
- React and Vite
- Pytest

## Repository structure

```text
backend/
  main.py             FastAPI application
  ingest.py           Constitution parsing and ingestion
  vector_store.py     Current exact and semantic retrieval
  llm_client.py       Ollama integration
  database/           PostgreSQL conversation storage
  inspector/          Parked local tracing prototype

frontend/
  src/                 React chat interface

todo.md                Research and implementation roadmap
compose.yaml           Local infrastructure
```

## Intended outputs

The project aims to produce:

- A working local constitutional RAG application
- A versioned evaluation dataset
- A reproducible semantic baseline
- A graph-augmented retriever
- Comparable experiment results
- Retrieval and latency benchmark tables
- Documented failure cases
- A tested implementation
- A research-oriented technical blog post

The value of the project will come from the quality and reproducibility of the comparison—not from assuming in advance that graph retrieval must be better.
