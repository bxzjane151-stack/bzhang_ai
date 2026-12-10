import pytest
import requests
from src.llm import OLLAMA_URL, ask_llm


def _ollama_up():
    try:
        requests.get(OLLAMA_URL, timeout=2)
        return True
    except requests.RequestException:
        return False


pytestmark = pytest.mark.skipif(not _ollama_up(), reason="Ollama not running")


def test_structured_output_follows_schema():
    schema = {"type": "object",
              "properties": {"answer": {"type": "boolean"}},
              "required": ["answer"]}
    out = ask_llm("Reply in JSON.", "Is 2 greater than 1?", schema)
    assert out == {"answer": True}