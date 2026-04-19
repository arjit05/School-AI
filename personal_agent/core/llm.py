"""
LLM interface — talks to Ollama's local HTTP server.

Ollama runs at http://localhost:11434 on your Mac.
We use Python's built-in urllib so there's no dependency on the ollama pip package.

Two functions:
  chat()    → full conversation with system prompt and history
  complete() → single prompt, no history (used for pattern extraction)
"""

import json
import urllib.request
import urllib.error

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "mistral"  # swap to "gpt-oss:20b" anytime for stronger reasoning


def chat(messages: list[dict], system: str = "") -> str:
    """
    Send a conversation to Ollama and get a response.

    messages is a list of {"role": "user"|"assistant", "content": str}
    system is an optional system prompt that shapes the model's persona.
    """
    # Build the full message list with optional system prompt prepended
    full_messages = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)

    payload = json.dumps({
        "model": MODEL,
        "messages": full_messages,
        "stream": False  # wait for full response before returning
    }).encode("utf-8")

    try:
        req = urllib.request.Request(
            OLLAMA_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data["message"]["content"].strip()

    except urllib.error.URLError as e:
        # Ollama not running — give a clear error
        raise RuntimeError(
            f"Cannot reach Ollama at {OLLAMA_URL}. "
            f"Make sure Ollama is running: open a new terminal and run 'ollama serve'. "
            f"Error: {e}"
        )


def complete(prompt: str) -> str:
    """Single-turn completion — simpler interface for extraction tasks."""
    return chat([{"role": "user", "content": prompt}])


def extract_json(prompt: str) -> dict | list | None:
    """
    Run a prompt and parse the response as JSON.
    Used for structured extraction (patterns, summaries, user model updates).
    Returns None if parsing fails — callers handle gracefully.
    """
    import re
    response = complete(prompt)
    # Strip markdown code fences if the model wraps in ```json ... ```
    cleaned = re.sub(r"```json|```", "", response).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None
