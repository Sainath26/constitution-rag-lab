import os
import re
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langsmith import traceable

BASE_DIR = Path(__file__).resolve().parent
CHROMA_PATH = Path(
    os.getenv("CHROMA_PATH", str(BASE_DIR /"data"/"chroma_data"))
).resolve()
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "constitution")
MAX_DISTANCE = 1.3
client = chromadb.PersistentClient(path=str(CHROMA_PATH))
collection = client.get_or_create_collection(
    name=COLLECTION_NAME,
    embedding_function=DefaultEmbeddingFunction(),
)

ARTICLE_QUERY_RE = re.compile(
    r"\b(?:article|art\.?)\s+(\d+(?:-?[A-Z]+)?)\b",
    re.IGNORECASE,
)


# Return the number of chunks stored in the local Chroma collection.
def document_count():
    return collection.count()


# Replace one source document's old chunks with newly generated chunks.
def store_chunks(chunks, source):
    collection.delete(where={"source": source})

    ids = []
    documents = []
    metadatas = []

    for chunk in chunks:
        metadata = chunk["metadata"]
        ids.append(
            f"{source}-article-{metadata['article_number']}-"
            f"chunk-{metadata['chunk_index']}"
        )
        documents.append(chunk["text"])
        metadatas.append(metadata)


    """
    Embedding happens here    
    """

    for start in range(0, len(ids), 100):
        end = start + 100
        collection.upsert(
            ids=ids[start:end],
            documents=documents[start:end],
            metadatas=metadatas[start:end],
        )

    return len(ids)



# Retrieve structured candidates when the question names an Article explicitly.
@traceable(
    run_type="retriever",
    name="article_retrieval",
)
def retrieve_by_article(question):
    article_numbers = [
        article_number.upper()
        for article_number in ARTICLE_QUERY_RE.findall(question)
    ]

    retrieval_result = {
        "query": question,
        "method": "exact_article",
        "requested_top_k": None,
        "effective_top_k": None,
        "resolved_articles": article_numbers,
        "returned_count": 0,
        "candidates": [],
    }

    if not article_numbers:
        return retrieval_result

    candidates = []

    for article_number in article_numbers:
        result = collection.get(
            where={"article_number": article_number},
            include=[
                "documents",
                "metadatas",
            ],
        )

        article_candidates = list(
            zip(
                result["ids"],
                result["documents"],
                result["metadatas"],
            )
        )

        article_candidates.sort(
            key=lambda item: int(
                (item[2] or {}).get("chunk_index", 0)
            )
        )

        for chunk_id, document, metadata in article_candidates:
            metadata = metadata or {}

            candidate = {
                "rank": len(candidates) + 1,
                "chunk_id": chunk_id,
                "text": document or "",
                "article_number": metadata.get("article_number"),
                "distance": None,
                "metadata": metadata,
            }

            candidates.append(candidate)

    retrieval_result["candidates"] = candidates
    retrieval_result["returned_count"] = len(candidates)

    return retrieval_result

# Select every chunk returned by exact Article lookup.
@traceable(run_type="chain", name="article_context_selection")
def select_article_context(retrieval_result):
    selected_candidates = retrieval_result["candidates"]

    selected_chunk_ids = [
        candidate["chunk_id"]
        for candidate in selected_candidates
    ]

    selected_documents = [
        candidate["text"]
        for candidate in selected_candidates
    ]

    context_text = "\n\n---\n\n".join(selected_documents)

    return {
        "threshold": None,
        "selected_chunk_ids": selected_chunk_ids,
        "rejected_candidates": [],
        "context_text": context_text,
        "context_character_count": len(context_text),
    }




# Retrieve the most semantically similar local chunks for a general question.
@traceable(
    run_type="retriever",
    name="vector_retrieval",
)
def retrieve_by_vector(question, limit):
    collection_size = collection.count()

    retrieval_result = {
        "query" : question,
        "method" : "semantic_vector",
        "requested_top_k" : limit,
        "effective_top_k" : min(limit, collection_size),
        "returned_count" : 0,
        "candidates" : [],
    }
    
    if not question.strip() or limit<=0  or collection_size ==0:
        return retrieval_result

    result = collection.query (
        query_texts = [question],
        n_results = retrieval_result["effective_top_k"],
        include = [
            "documents",
            "distances",
            "metadatas",
        ],
    )

    ids = result["ids"][0]
    documents = result["documents"][0]
    distances = result["distances"][0]
    metadatas = result["metadatas"][0]

    candidates = []

    for rank, (chunk_id, document, distance, metadata) in enumerate(
        zip(ids, documents, distances, metadatas),
        start = 1,
    ):
        metadata = metadata or {}
        candidate = {
            "rank" : rank,
            "chunk_id" : chunk_id,
            "text" : document or "",
            "article_number" : metadata.get("article_number"),
            "distance" : distance,
            "metadata" : metadata
        }
        candidates.append(candidate)

    retrieval_result["candidates"] = candidates
    retrieval_result["returned_count"] = len(candidates)

    return retrieval_result
@traceable(
    run_type="chain",
    name="vector_context_selection",
)
def select_vector_context(
    retrieval_result,
    threshold=MAX_DISTANCE,
):
    selected_documents = []
    selected_chunk_ids = []
    rejected_candidates = []

    for candidate in retrieval_result["candidates"]:
        distance = candidate["distance"]

        if distance is not None and distance <= threshold:
            selected_documents.append(candidate["text"])
            selected_chunk_ids.append(candidate["chunk_id"])
        else:
            reason = (
                "missing_distance"
                if distance is None
                else "distance_above_threshold"
            )

            rejected_candidates.append({
                "rank": candidate["rank"],
                "chunk_id": candidate["chunk_id"],
                "distance": distance,
                "reason": reason,
            })

    context_text = "\n\n---\n\n".join(selected_documents)

    return {
        "threshold": threshold,
        "selected_chunk_ids": selected_chunk_ids,
        "rejected_candidates": rejected_candidates,
        "context_text": context_text,
        "context_character_count": len(context_text),
    }



# Use exact Article retrieval first, then fall back to semantic vector search.
@traceable(
    run_type="chain",
    name="retrieval_router",
)
def retrieve_context(question, limit=5):
    if not question.strip() or collection.count() == 0:
        return ""

    article_retrieval = retrieve_by_article(question)

    if article_retrieval["candidates"]:
        article_selection = select_article_context(article_retrieval)

        return article_selection["context_text"]

    vector_retrieval = retrieve_by_vector(question,limit)

    vector_selection = select_vector_context(vector_retrieval)

    return vector_selection["context_text"]
