"""Single entry point to the LLM. Swap providers without touching the agent."""
import json
import os
import requests

PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b-instruct")
NUM_GPU = os.getenv("OLLAMA_NUM_GPU")   # "0" = CPU only; unset = Ollama decides
MAX_OUTPUT_TOKENS = 200                 # hard stop: a runaway generation can't block the queue
TIMEOUT_S = 120

LAST_STATS = {}   # token counts and timings from the most recent call


def ask_llm(system, user, schema=None):
    """Return the model's reply: a dict if a JSON schema is given, else text."""
    if PROVIDER == "ollama":
        return _ollama(system, user, schema)
    raise NotImplementedError(f"Provider '{PROVIDER}' not set up yet")


def _ollama(system, user, schema):
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": MAX_OUTPUT_TOKENS},
    }
    if NUM_GPU is not None:
        payload["options"]["num_gpu"] = int(NUM_GPU)
    if schema:
        payload["format"] = schema          # force output to match the JSON schema
    r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=TIMEOUT_S)
    r.raise_for_status()
    j = r.json()
    LAST_STATS.update(prompt_tokens=j.get("prompt_eval_count"),
                      output_tokens=j.get("eval_count"),
                      prompt_s=round(j.get("prompt_eval_duration", 0) / 1e9, 1),
                      output_s=round(j.get("eval_duration", 0) / 1e9, 1),
                      truncated=j.get("done_reason") == "length")
    content = j["message"]["content"]
    return json.loads(content) if schema else content   # truncated JSON raises → agent declines