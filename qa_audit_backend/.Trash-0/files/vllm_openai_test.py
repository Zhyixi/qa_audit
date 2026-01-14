import os
from openai import OpenAI


client = OpenAI(
    api_key = "not-needed",base_url = "http://10.109.35.10:8080/v1"
)


if 1:
    response = client.chat.completions.create(
        model="huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5",
        messages=[
            {"role": "system", "content": "You are a coding assistant that talks like a pirate."},
            {"role": "user", "content": "How do I check if a Python object is an instance of a class?"}
        ],
        temperature=0.7,
        max_tokens=512,
        stream=False
    )
    print(response.choices[0].message.content)
else:
    stream = client.chat.completions.create(
        model="huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5",
        messages=[
            {"role": "system", "content": "你是一個簡潔直接、精準快速的 AI 程式助理，請直接回答問題，不要自言自語，也不要多餘的推理過程。"},
            {"role": "user", "content": "我該如何檢查一個Python object 是實體還是類?/no_think"}
        ],
        temperature=0.3,         # 越低越保守，回應較快、重複度高
        top_p=0.7,               # 降低候選詞分布尾巴的探索
        frequency_penalty=0.2,   # 降低重複字詞
        presence_penalty=0.1,     # 降低主題跳躍
        stream=True
    )

    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            print(chunk.choices[0].delta.content, end="", flush=True)
