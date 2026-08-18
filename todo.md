---
---

## TODO

Immediate next step:

1. Add decorators to Inspector and a minimal UI
2. Get golden QnA
3. Dockerise after a stability checkpoint

### 2. Create a local semantic-RAG baseline

- [x] Replace Bedrock generation with Ollama.
- [x] Use a local embedding model.
- [x] Store embeddings in persistent ChromaDB.
- [x] Retain the existing context-aware chunking.
- [x] Preserve Part, Article, heading and chunk metadata.
- [x] Confirm the chatbot works without AWS credentials.
- [x] Confirm Chroma data survives application restarts.

### 3. Create the evaluation dataset

- [ ] Write 15–20 manually reviewed questions.
- [ ] Include direct, paraphrased, cross-Article, thematic and unanswerable questions.
- [ ] Record the expected Article or Articles for each question.
- [ ] Store the dataset as JSON.

### 4. Build semantic-retrieval evals

- [ ] Run every question through Chroma.
- [ ] Record retrieved Articles and rankings.
- [ ] Calculate Recall@1, Recall@3, Recall@5 and MRR.
- [ ] Measure retrieval latency.
- [ ] Save results to CSV and JSON.

### 5. Add Neo4j locally

- [ ] Run Neo4j Community Edition through Docker.
- [ ] Create Document, Part, Article and Clause nodes.
- [ ] Create structural and Article-reference relationships.
- [ ] Map Neo4j nodes to the same chunk IDs stored in Chroma.
- [ ] Prevent duplicate nodes and relationships.

### 6. Build graph-augmented retrieval

- [ ] Use Chroma to find initial seed Articles.
- [ ] Expand from seed Articles through Neo4j relationships.
- [ ] Limit graph traversal depth and context size.
- [ ] Return results using the same schema as semantic retrieval.
- [ ] Record graph-retrieval latency.

### 7. Compare both systems

- [ ] Run the same evaluation dataset through both retrievers.
- [ ] Compare Recall@K, MRR, Article coverage and latency.
- [ ] Compare results by question category.
- [ ] Identify where graph expansion helps.
- [ ] Identify where graph expansion adds complexity without improving retrieval.

### 8. Add tests

- [ ] Test Constitution parsing and Article metadata.
- [ ] Test persistent Chroma ingestion.
- [ ] Test known Article retrieval.
- [ ] Test Neo4j node and relationship creation.
- [ ] Test graph expansion.
- [ ] Test evaluation metric calculations.
- [ ] Add regression tests after establishing real baseline scores.

### 9. Final deliverables

- [ ] Working local application.
- [ ] Chroma semantic retriever.
- [ ] Neo4j graph retriever.
- [ ] Versioned evaluation dataset.
- [ ] Reproducible evaluation runner.
- [ ] Passing pytest suite.
- [ ] Benchmark CSV and summary table.
- [ ] README with setup and architecture.
- [ ] Blog based only on the actual results.

## Running Evals

The same evaluation dataset will be run against:

- `chroma_semantic`
- `neo4j_graph`

Each question will include the expected Article or Articles so the retrieved results can be scored automatically.

### Evals

| Eval                           | What it measures                                                                                 |
| ------------------------------ | ------------------------------------------------------------------------------------------------ |
| **Recall@1 / @3 / @5**         | Whether the expected Articles appear within the first 1, 3 or 5 retrieved results.               |
| **Mean Reciprocal Rank (MRR)** | How highly the first correct Article is ranked.                                                  |
| **Article Coverage**           | How many of the expected Articles were retrieved, especially for cross-Article questions.        |
| **Precision@K**                | How many of the retrieved Articles are relevant rather than unnecessary context.                 |
| **Citation Precision**         | Whether the Articles cited in the final answer are valid and supported by the retrieved context. |
| **Citation Recall**            | Whether the answer cites all expected Articles needed to answer the question.                    |
| **Unsupported Citation Count** | Whether the model mentions Articles that were not present in the retrieved evidence.             |
| **Abstention Accuracy**        | Whether the system correctly refuses questions that cannot be answered from the Constitution.    |
| **Retrieval Latency**          | How long each retrieval method takes to return context.                                          |
| **Total Response Latency**     | How long retrieval and answer generation take together.                                          |
| **Error Rate**                 | How often retrieval or generation fails.                                                         |

### Question Categories

The eval dataset will contain:

- Direct Article lookup questions
- Paraphrased questions
- Cross-Article questions
- Broad thematic questions
- Unanswerable questions

Results will be compared both overall and by question category.

### Example Evaluation Item

```json
{
  "id": "cross_article_001",
  "category": "cross_article",
  "question": "How do Articles 14 and 15 work together to protect equality?",
  "expected_articles": ["14", "15"],
  "should_abstain": false
}
```

---

# Architecture

```text
Constitution of India
        |
        v
Context-aware parser and chunker
        |
        +----------------------------+
        |                            |
        v                            v
ChromaDB                         Neo4j
Semantic chunks                 Articles, clauses,
and embeddings                  references and relationships
        |                            |
        v                            v
Semantic Retriever             Graph Retriever
        |                            |
        +-------------+--------------+
                      |
                      v
               Same local LLM
                      |
                      v
        Answer, citations and metrics
```
