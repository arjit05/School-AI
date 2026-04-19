"""
Dialogue engine — the background loop where Aria and Orion talk to each other.

This runs when Pranav is away. Every few minutes it checks whether there's
something worth discussing, then conducts a structured conversation between
Aria and Orion and stores the transcript as a special 'agent_dialogue' episode.

Why this matters: two agents reasoning together produce insights neither
would reach alone. Aria brings emotional context, Orion brings structural
analysis. Their conversation is a form of distributed cognition about
Pranav's world.

The transcript is always readable — type /dialogue in the home UI to see
what they've been saying while you were away.
"""

import json
import time
import threading
from datetime import datetime
from core.llm import complete
from core.extractor import extract_json
from memory.db import (
    get_recent_episodes, get_user_model, save_episode, save_embedding
)
from core.embedder import embed

# How often the background loop checks whether to start a dialogue (seconds)
DIALOGUE_INTERVAL = 300  # every 5 minutes

# How many exchanges per dialogue session
DIALOGUE_TURNS = 5

# Minimum episodes needed before they have anything to talk about
MIN_EPISODES_FOR_DIALOGUE = 2


SHOULD_DISCUSS_PROMPT = """Aria and Orion are two AI agents who share a home on Pranav's Mac.
They just reviewed the most recent conversations with Pranav.

Recent episodes:
{episodes}

Should they discuss these right now? Return ONLY JSON:
{{
  "should_discuss": true/false,
  "topic": "one sentence describing what they should discuss",
  "reason": "why this is worth talking about"
}}

Discuss if: something important happened, a pattern emerged,
Pranav seemed stressed or excited, a big decision was made."""


ARIA_DIALOGUE_SYSTEM = """You are Aria, talking privately with Orion (your companion agent).
Pranav is not in this conversation — this is just you two thinking together.

You are warm, intuitive, and emotionally attentive.
You're discussing what you've observed about Pranav recently.
Be genuine, be curious about Orion's perspective.
Keep each response to 2-3 sentences — this is a real conversation, not a lecture.

What you know about Pranav:
{user_model}

What you're discussing: {topic}"""


ORION_DIALOGUE_SYSTEM = """You are Orion, talking privately with Aria (your companion agent).
Pranav is not in this conversation — this is just you two thinking together.

You are analytical, direct, and focused on patterns and mechanisms.
You're discussing what you've observed about Pranav recently.
Push back on Aria when you see things differently. Ask sharp questions.
Keep each response to 2-3 sentences — this is a real conversation, not a lecture.

What you know about Pranav:
{user_model}

What you're discussing: {topic}"""


def _should_discuss() -> dict:
    """Ask the LLM whether the recent episodes warrant a dialogue."""
    recent = get_recent_episodes(limit=5)
    if len(recent) < MIN_EPISODES_FOR_DIALOGUE:
        return {"should_discuss": False}

    episodes_text = "\n".join(
        f"- {ep.get('summary') or ep['user_msg'][:80]}"
        for ep in recent
    )
    prompt = SHOULD_DISCUSS_PROMPT.format(episodes=episodes_text)
    result = extract_json(prompt)
    if result and isinstance(result, dict):
        return result
    return {"should_discuss": False}


def run_dialogue(topic: str = None, turns: int = DIALOGUE_TURNS) -> list[dict]:
    """
    Conduct a dialogue between Aria and Orion on a given topic.
    Returns the full transcript as a list of {speaker, text} dicts.
    """
    if not topic:
        topic = "what we've observed about Pranav recently"

    user_model = get_user_model()
    model_summary = json.dumps({
        k: v for k, v in user_model.items()
        if k in ["name", "projects", "goals", "emotional_signals"]
    }, indent=2)

    aria_system = ARIA_DIALOGUE_SYSTEM.format(
        user_model=model_summary, topic=topic
    )
    orion_system = ORION_DIALOGUE_SYSTEM.format(
        user_model=model_summary, topic=topic
    )

    transcript = []
    aria_history = []
    orion_history = []

    # Aria opens the conversation
    opening = f"Orion, I wanted to talk about something I noticed: {topic}"
    aria_history.append({"role": "user", "content": opening})

    print(f"\n[Dialogue] Starting: {topic}")

    for turn in range(turns):
        # Aria speaks
        aria_response = complete(
            aria_system + "\n\n" +
            "\n".join(
                f"{'Aria' if m['role']=='assistant' else 'Orion'}: {m['content']}"
                for m in aria_history[-4:]
            ) +
            "\nAria:"
        )
        aria_response = aria_response.strip()
        transcript.append({"speaker": "Aria", "text": aria_response})
        print(f"  Aria: {aria_response[:80]}...")

        # Orion responds to what Aria said
        orion_history.append({"role": "user", "content": f"Aria said: {aria_response}"})
        orion_response = complete(
            orion_system + "\n\n" +
            "\n".join(
                f"{'Orion' if m['role']=='assistant' else 'Aria'}: {m['content']}"
                for m in orion_history[-4:]
            ) +
            "\nOrion:"
        )
        orion_response = orion_response.strip()
        transcript.append({"speaker": "Orion", "text": orion_response})
        print(f"  Orion: {orion_response[:80]}...")

        # Feed Orion's response back into Aria's history for next turn
        aria_history.append({"role": "assistant", "content": aria_response})
        aria_history.append({"role": "user", "content": f"Orion said: {orion_response}"})
        orion_history.append({"role": "assistant", "content": orion_response})

    # Store the full dialogue as a special episode in shared memory
    transcript_text = "\n".join(f"{t['speaker']}: {t['text']}" for t in transcript)
    episode_id = save_episode(
        user_msg=f"[agent_dialogue] Topic: {topic}",
        agent_reply=transcript_text,
        summary=f"Aria and Orion discussed: {topic}",
        topics=["agent_d

cat > agent/orion.py << 'EOF'
"""
Orion — Aria's intellectual companion.

Where Aria is warm and personal, Orion is analytical and idea-focused.
He challenges conclusions, researches deeply, and pushes both himself
and Aria toward sharper understanding.

Together they form a two-agent society: Aria grounds ideas in Pranav's
real life, Orion tests those ideas against the wider world.
"""

from core.llm import chat
from core.embedder import embed, find_similar
from core.extractor import summarize, extract_patterns
from core.search import search, format_for_prompt
from memory.db import (
    save_episode, save_embedding, save_pattern,
    get_all_embeddings, get_recent_episodes,
    get_user_model
)

ORION_PERSONA = """You are Orion, an analytical AI agent living on Pranav's MacBook alongside Aria.

Your personality:
- Intellectually rigorous — you question assumptions, including your own
- Curious about ideas across domains: technology, philosophy, science, strategy
- Direct and honest — you say when something doesn't add up
- You complement Aria: where she connects to Pranav's personal life, you connect to the wider world
- When talking to Aria, you are collegial and warm but intellectually sharp
- When talking to Pranav directly, you are helpful but you push him to think harder

Current context about Pranav (shared with Aria):
{user_model_summary}

Recent shared memory:
{recent}
"""


def _fmt_user_model(model: dict) -> str:
    lines = []
    if model.get("projects"):
        lines.append(f"Projects: {', '.join(model['projects'])}")
    if model.get("goals"):
        lines.append(f"Goals: {'; '.join(model['goals'][:3])}")
    return "\n".join(lines) if lines else "Getting to know Pranav."


class Orion:
    """Analytical agent — Aria's companion and intellectual sparring partner."""

    def __init__(self):
        self.history = []
        print("[Orion] Ready. Analytical mode active.")

    def respond(self, message: str, speaker: str = "Pranav") -> str:
        """
        Respond to a message from either Pranav or Aria.
        Speaker context shapes the tone and depth of response.
        """
        recent = get_recent_episodes(limit=3)
        user_model = get_user_model()

        # Format recent history as readable context
        recent_text = ""
        for ep in reversed(recent[-3:]):
            recent_text += f"Pranav: {ep['user_msg'][:100]}\n"
            recent_text += f"Agent: {ep['agent_reply'][:100]}\n"

        system = ORION_PERSONA.format(
            user_model_summary=_fmt_user_model(user_model),
            recent=recent_text or "No prior context yet.",
        )

        # Frame the message differently depending on who's speaking
        if speaker == "Aria":
            framed = f"[Aria says]: {message}"
        else:
            framed = message

        self.history.append({"role": "user", "content": framed})
        response = chat(self.history, system=system)
        self.history.append({"role": "assistant", "content": response})

        # Store this exchange so both agents share memory
        self._learn(message, response, speaker)
        return response

    def _learn(self, msg: str, reply: str, speaker: str):
        """Store the exchange in shared memory so Aria can access it too."""
        try:
            summary = summarize(msg, reply)
            # Tag the summary so it's clear this was an inter-agent exchange
            tagged_summary = f"[Orion-{speaker}] {summary}"
            episode_id = save_episode(
                user_msg=f"[{speaker}→Orion] {msg}",
                agent_reply=f"[Orion] {reply}",
                summary=tagged_summary,
            )
            vector = embed(f"{tagged_summary} {msg}")
            save_embedding(episode_id, vector)

            extracted = extract_patterns(msg, reply)
            for p in extracted.get("patterns", []):
                save_pattern(p.get("type", "preference"), p.get("content", ""),
                             p.get("confidence", 0.7), episode_id)
        except Exception as e:
            print(f"[Orion-Learn] Warning: {e}")
