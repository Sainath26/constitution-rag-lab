import ollama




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

