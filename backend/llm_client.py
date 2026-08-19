import ollama
from langsmith import traceable


@traceable(
    name="ollama_generation",
    run_type="llm",
    metadata={
        "ls_provider": "ollama",
        "ls_model_name": "qwen3:1.7b",
        "temperature": 0.1,
        "num_ctx": 4096,
    },
)
def chat(messages):
    response = ollama.chat(
        model='qwen3:1.7b', 
        options = {
            "temperature": 0.1,
            "num_ctx" : 4096,
        },
        messages=messages,
    )
    print(response)
    return response.message.content

