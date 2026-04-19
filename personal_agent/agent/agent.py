"""
Personal agent — the main conversation loop.

On every message:
  1. Retrieve relevant memories via semantic search
  2. Build a rich context prompt from those memories + user model
  3. Call Mistral with that context
  4. Run the learning loop: summarize, extract patterns, update user model
  5. Store everything in the database

The agent gets smarter with every single exchange.
"""

import json
from core.llm import chat
from core.embedder import embed, find_similar
from core.extractor import summarize, extract_patterns, update_user_model
from memory.db import (
    initialize, save_episode, save_embedding, save_pattern,
    get_all_embeddings, get_recent_episodes, get_patterns,
    get_user_model, update_user_model as db_update_user_model
)

# How many past memories to inject into each conversation
TOP_K_MEMORIES = 4
# How many recent exchanges to always include (recency bias)
RECENT_ALWAYS_INCLUDE = 2


SYSTEM_PROMPT = """You are a personal AI agent running entirely on {name}'s computer.
You know them well. Here is what you know about them:

{user_model_summary}

Recent conversation history:
{recent_context}

Relevant memories from the past:
{retrieved_memories}

Respond as a thoughtful personal agent who knows this person deeply.
Be concise, direct, and personally relevant. Reference past context naturally
when it's relevant — not mechanically. If you don't know something, say so clearly."""


def _format_user_model(model: dict) -> str:
    """Convert the user model dict into a readable summary for the system prompt."""
    lines = []
    if model.get("projects"):
        lines.append(f"Projects: {', '.join(model['projects'])}")
    if model.get("preferences"):
        lines.append(f"Preferences: {'; '.join(model['preferences'][:5])}")
    if model.get("thinking_style"):
        lines.append(f"Thinking style: {'; '.join(model['thinking_style'][:3])}")
    if model.get("goals"):
        lines.append(f"Current goals: {'; '.join(model['goals'][:4])}")
    return "\n".join(lines) if lines else "Still learning about you — just getting started."


def _format_memories(memories: list[dict]) -> str:
    """Format retrieved memories for injection into the prompt."""
    if not memories:
        return "No relevant past context found."
    lines = []
    for m in memories:
        summary = m.get("summary") or m.get("user_msg", "")[:80]
        score = m.get("similarity", 0)
        lines.append(f"- [{score:.2f}] {summary}")
    return "\n".join(lines)


def _format_recent(recent: list[dict]) -> str:
    """Format recent episodes for context continuity."""
    if not recent:
        return "No previous conversations yet."
    lines = []
    for ep in reversed(recent):  # chronological order
        lines.append(f"You: {ep['user_msg'][:120]}")
        lines.append(f"Agent: {ep['agent_reply'][:120]}")
    return "\n".join(lines)


class PersonalAgent:
    """
    The personal agent. Maintains conversation history in memory
    and triggers the learning loop after each exchange.
    """

    def __init__(self):
        # Initialize database on first run
        initialize()
        self.conversation_history = []  # in-memory history for current session
        print("[Agent] Personal agent initialized. Memory database ready.")

    def respond(self, user_message: str) -> str:
        """
        Main entry point. Takes a user message, returns agent response.
        Runs the full retrieve → reason → learn cycle.
        """

        # ── Step 1: Retrieve relevant memories ────────────────────────
        all_embeddings = get_all_embeddings()
        retrieved = find_similar(user_message, all_embeddings, top_k=TOP_K_MEMORIES)
        recent = get_recent_episodes(limit=RECENT_ALWAYS_INCLUDE)
        user_model = get_user_model()

        # ── Step 2: Build system prompt with injected context ──────────
        system = SYSTEM_PROMPT.format(
            name=user_model.get("name", "you"),
            user_model_summary=_format_user_model(user_model),
            recent_context=_format_recent(recent),
            retrieved_memories=_format_memories(retrieved),
        )

        # ── Step 3: Call Mistral ───────────────────────────────────────
        # Add the new message to in-session history
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })

        response = chat(self.conversation_history, system=system)

        # Record the response in history for multi-turn coherence
        self.conversation_history.append({
            "role": "assistant",
            "content": response
        })

        # ── Step 4: Learning loop (runs after every exchange) ──────────
        self._learn(user_message, response)

        return response

    def _learn(self, user_msg: str, agent_reply: str):
        """
        The learning loop. Extracts meaning from the exchange and
        updates all memory structures. This is what makes the agent
        smarter over time.
        """
        try:
            # Generate a summary for this episode
            summary = summarize(user_msg, agent_reply)

            # Store the raw episode
            episode_id = save_episode(
                user_msg=user_msg,
                agent_reply=agent_reply,
                summary=summary,
            )

            # Generate and store embedding for future retrieval
            # We embed the summary + user message together for richer search
            embedding_text = f"{summary} {user_msg}"
            vector = embed(embedding_text)
            save_embedding(episode_id, vector)

            # Extract patterns about the user
            extracted = extract_patterns(user_msg, agent_reply)

            # Store each extracted pattern
            for pattern in extracted.get("patterns", []):
                save_pattern(
                    type_=pattern.get("type", "preference"),
                    content=pattern.get("content", ""),
                    confidence=pattern.get("confidence", 0.7),
                    source_episode=episode_id,
                )

            # Update the synthesized user model
            if extracted.get("patterns"):
                current_model = get_user_model()
                updated_model = update_user_model(current_model, extracted["patterns"])
                db_update_user_model(updated_model)

            print(f"[Learn] Episode {episode_id} stored. "
                  f"Patterns: {len(extracted.get('patterns', []))}. "
                  f"Topics: {extracted.get('topics', [])}")

        except Exception as e:
            # Learning failures should never crash the conversation
            print(f"[Learn] Warning: learning loop failed: {e}")
