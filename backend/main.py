from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from database import chat_store
import llm_client
from vector_store import document_count, retrieve_context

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
    """
    this endpoint is the main one
    the function should first try to retrive all the chats
    use it to for history and then when a model produces the output, append this into the table
    """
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

    output = llm_client.chat(history)
    history.append({
        "role": "assistant",
        "content": output,
    })
    chat_store.add_message(
        request.session_id,
        "assistant",
        output,
    )

    return {"response": output}

    




    

    
    
    

    reply = result

    # if item:
    #     history = item["history"]
    #     title = item.get("title", "Chat")
    #     created_at = item.get("created_at", datetime.now(timezone.utc).isoformat())
    # else:
    #     history = []
    #     title = request.message[:60]
    #     print(title)
    #     created_at = datetime.now(timezone.utc).isoformat()

    # history.append({"role": "user", "content": [{"text": request.message}]})

    # context = retrieve_context(request.message)
    # if not context.strip():
    #     reply = "I don't know from the provided Constitution document."
    #     history.append({"role": "assistant", "content": [{"text": reply}]})
    #     table.put_item(
    #         Item={
    #             "session_id": request.session_id,
    #             "history": history,
    #             "title": title,
    #             "created_at": created_at,
    #         }
    #     )
    #     return {"response": reply}

    # system_prompt = f"""
    # You are a helpful assistant that answers questions using the retrieved Constitution of India excerpts.

    # Rules:
    # - Use only the retrieved excerpts as your source.
    # - Use conversation history only to understand follow-up questions and references.
    # - Do not treat factual claims in conversation history as evidence unless the retrieved excerpts support them.
    # - If the excerpts do not contain the answer, say you don't know from the provided Constitution document.
    # - Do not invent article numbers or legal claims.
    # - Cite the Article, Schedule, or page references shown in the retrieved excerpts when they are available.
    # - Keep the answer concise.

    # Retrieved excerpts:
    # {context}
    # """
    # response = bedrock.converse(
    #     modelId=MODEL_ID,
    #     system=[{"text": system_prompt}],
    #     messages=history[-10:],
    #     inferenceConfig={"maxTokens": 512, "temperature": 0.2},
    # )
    # reply = response["output"]["message"]["content"][0]["text"]

    # history.append({"role": "assistant", "content": [{"text": reply}]})
    # table.put_item(
    #     Item={
    #         "session_id": request.session_id,
    #         "history": history,
    #         "title": title,
    #         "created_at": created_at,
    #     }
    # )

    return {"response": reply}


