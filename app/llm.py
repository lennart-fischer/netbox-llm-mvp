import os
import requests


def call_llm(system_prompt: str, user_prompt: str) -> str:
    base_url = os.getenv("LMSTUDIO_BASE_URL")
    model = os.getenv("LMSTUDIO_MODEL")

    if not base_url:
        raise ValueError("LMSTUDIO_BASE_URL ist nicht gesetzt. Prüfe deine .env.")
    if not model:
        raise ValueError("LMSTUDIO_MODEL ist nicht gesetzt. Prüfe deine .env.")

    r = requests.post(
        f"{base_url}/chat/completions",
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0,
        },
        timeout=60,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]