import os
import re
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction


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


# Retrieve all ordered chunks when the question names an Article explicitly.
def retrieve_by_article(question):
    article_numbers = ARTICLE_QUERY_RE.findall(question)
    if not article_numbers:
        return ""

    documents = []
    for article_number in article_numbers:
        result = collection.get(
            where={"article_number": article_number.upper()},
            include=["documents", "metadatas"],
        )
        pairs = sorted(
            zip(result.get("documents", []), result.get("metadatas", [])),
            key=lambda item: int(item[1]["chunk_index"]),
        )
        documents.extend(document for document, _ in pairs)
    return "\n\n---\n\n".join(documents)


# Retrieve the most semantically similar local chunks for a general question.
def retrieve_by_vector(question, limit):
    result = collection.query(
        query_texts=[question],
        n_results=min(limit, collection.count()),
        include=["documents", "distances"],
    )

    accepted_documents = []

    for document, distance in zip(
        result["documents"][0],
        result["distances"][0],
    ):
        if distance <= MAX_DISTANCE:
            accepted_documents.append(document)
    print("retrived by vector")
    print(accepted_documents)
    
    return "\n\n---\n\n".join(accepted_documents)

# Use exact Article retrieval first, then fall back to semantic vector search.
def retrieve_context(question, limit=5):
    if not question.strip() or collection.count() == 0:
        return ""

    article_context = retrieve_by_article(question)
    
    
    if article_context:
        return article_context
    
    
    return retrieve_by_vector(question, limit)
