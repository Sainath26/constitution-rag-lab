from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from vector_store import retrieve_context, document_count
from database import chat_store
import llm_client

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str
    message: str


@app.get("/")
def health():
    return {"status": "ok", "indexed_chunks": document_count()}


@app.get("/sessions")
def list_sessions():
    result = chat_store.list_sessions()
    return {"sessions": result}


@app.get("/sessions/{session_id}")
def get_session(session_id: str):
    result = chat_store.get_session(session_id)
    if result:
        return {"session": result}
    else:
        return {"error": "Session not found"}




@app.post("/chat")
def chat(request: ChatRequest):
    session = chat_store.get_session(request.session_id)

    if session is None:
        chat_store.create_session(
            request.session_id,
            request.message[:60],
        )

    chat_store.add_message(
        request.session_id,
        "user",
        request.message,
    )

    message_rows = chat_store.get_messages(request.session_id)
    history = []

    for message in message_rows:
        formatted_message = {
            "role": message["role"],
            "content": message["message_text"],
        }
        history.append(formatted_message)

    context = retrieve_context(
        request.message,
        limit=2,
    )

    if not context.strip():
        output = "I don't know from the provided Constitution document."

        chat_store.add_message(
            request.session_id,
            "assistant",
            output,
        )

        return {"response": output}

    system_prompt = f"""
    You are a helpful assistant that answers questions using retrieved excerpts
    from the Constitution of India.

    Rules:
    - Use only the retrieved excerpts as evidence.
    - Use conversation history only to understand follow-up questions.
    - Do not treat claims in the conversation as evidence unless the excerpts support them.
    - If the excerpts do not contain the answer, say you don't know from the provided Constitution document.
    - Do not invent Article numbers or legal claims.
    - Cite Article, Schedule, or page references when they appear in the excerpts.
    - Keep the answer concise.

    Retrieved excerpts:
    <context>
    {context}
    </context>
    """

    model_messages = [
        {
            "role": "system",
            "content": system_prompt,
        }
    ]

    model_messages.extend(history[-4:])

    output = llm_client.chat(model_messages)

    chat_store.add_message(
        request.session_id,
        "assistant",
        output,
    )

    return {"response": output}
