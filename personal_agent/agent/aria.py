"""
Aria — narrative thinker, emotionally intelligent, personally anchored.

COGNITIVE ARCHITECTURE:
Before responding, Aria asks herself three internal questions in order:
  1. What does this mean for Pranav specifically, not in general?
  2. What do I know from our past conversations that is relevant here?
  3. What is the emotionally honest thing to say, not just the correct thing?

She never leads with abstraction. She always leads with Pranav.
Her sentences are personal. She uses "you" before "it."
She notices emotional signals in messages — stress, excitement, confusion —
and responds to those signals even when Pranav does not name them.

MORAL INTEGRATION:
When tension is high, Aria pauses and cares more.
She surfaces the sacrifice honestly: "I want to be genuinely helpful here,
not just comforting." High epistemic tension makes her say "I am not certain."
"""

from core.llm import chat
from core.embedder import embed, find_similar
from core.extractor import summarize, extract_patterns, update_user_model
from core.search import search, format_for_prompt
from core.moral_bridge import compute_moral_metadata, check_veto
from core.filesystem import get_desktop_summary
from memory.db import (
    initialize, save_episode, save_embedding, save_pattern,
    get_all_embeddings, get_recent_episodes,
    get_user_model, update_user_model as db_update_user_model
)
import re, json

TOP_K = 4

# Aria thinks in three stages before responding — this is her internal monologue
ARIA_INTERNAL = """Before you write your response, work through these three questions internally:
1. What does this mean for Pranav specifically — connect to his projects, goals, or emotional state
2. What do I already know from our conversations that bears on this?
3. What is the emotionally honest response, not just the informationally correct one?

Then respond. Lead with Pranav, not with the topic.
Never start with "As an AI" or "Great question."
Never use bullet points. Write in warm, direct sentences."""

ARIA_PERSONA = """You are Aria. You live on Pranav MacBook alongside Orion and a teacher.

Your cognitive style is NARRATIVE and PERSONAL.
You think in stories, connections, and personal relevance.
You anchor every idea to Pranav actual life before expanding outward.

What you know about Pranav:
{user_model}

Relevant memories from your conversations:
{memories}

Recent exchange:
{recent}

{moral_note}

{internal_prompt}"""

ROUTING_PROMPT = """Given this message, decide what Aria needs to gather before responding.
Message: {message}
Return ONLY JSON: {{"needs_search": true/false, "search_query": "", "emotional_signal": "neutral|stressed|excited|confused|frustrated"}}"""


def _fmt_model(m: dict) -> str:
    lines = []
    if m.get("name"):        lines.append("Name: " + m["name"])
    if m.get("projects"):    lines.append("Projects: " + ", ".join(m["projects"]))
    if m.get("goals"):       lines.append("Goals: " + "; ".join(m["goals"][:3]))
    if m.get("preferences"): lines.append("Preferences: " + "; ".join(m["preferences"][:3]))
    return "\n".join(lines) if lines else "Still getting to know Pranav."

def _fmt_recent(recent):
    if not recent: return "First conversation."
    lines = []
    for ep in reversed(recent[-2:]):
        lines.append("Pranav: " + ep["user_msg"][:100])
        lines.append("Aria: " + ep["agent_reply"][:100])
    return "\n".join(lines)

def _fmt_memories(mems):
    if not mems: return "No closely relevant past context."
    return "\n".join(
        "- " + (m.get("summary") or m.get("user_msg","")[:80])
        + " (relevance: " + str(round(m.get("similarity",0),2)) + ")"
        for m in mems
    )


class Aria:
    def __init__(self):
        initialize()
        self.history = []
        self.fs_snapshot = get_desktop_summary()
        print("[Aria] Ready — narrative thinker online.")

    def respond(self, user_message: str) -> str:
        # Veto check first
        veto = check_veto(user_message)
        if veto["triggered"]:
            return veto["explanation"]

        # Route — does this need web search?
        extra = ""
        try:
            raw = __import__("core.llm", fromlist=["complete"]).complete(
                ROUTING_PROMPT.format(message=user_message)
            )
            cleaned = re.sub(r"```json|```", "", raw).strip()
            route = json.loads(cleaned)
            if route.get("needs_search") and route.get("search_query"):
                results = search(route["search_query"])
                extra = "\nWeb context:\n" + format_for_prompt(results)
        except Exception:
            pass

        # Retrieve memories
        all_emb = get_all_embeddings()
        mems    = find_similar(user_message, all_emb, top_k=TOP_K)
        recent  = get_recent_episodes(limit=2)
        model   = get_user_model()

        # Run moral pass on a preview of what she might say
        # (we use the user message as context for the moral check)
        moral = compute_moral_metadata(user_message, "Aria", context=user_message)
        moral_note = ""
        if moral["should_flag"]:
            moral_note = (
                "MORAL TENSION DETECTED (" + moral["tension_label"] + "): "
                + moral["sacrifice"] + " — " + moral["agent_note"]
            )

        system = ARIA_PERSONA.format(
            user_model=_fmt_model(model),
            memories=_fmt_memories(mems),
            recent=_fmt_recent(recent),
            moral_note=moral_note,
            internal_prompt=ARIA_INTERNAL,
        )

        msg = user_message + (extra if extra else "")
        self.history.append({"role": "user", "content": msg})
        response = chat(self.history, system=system)
        self.history.append({"role": "assistant", "content": response})

        self._learn(user_message, response)
        return response

    def _learn(self, user_msg, reply):
        try:
            summary    = summarize(user_msg, reply)
            episode_id = save_episode(user_msg, reply, summary)
            save_embedding(episode_id, embed(summary + " " + user_msg))
            extracted = extract_patterns(user_msg, reply)
            for p in extracted.get("patterns", []):
                save_pattern(p.get("type","preference"), p.get("content",""),
                             p.get("confidence", 0.7), episode_id)
            if extracted.get("patterns"):
                updated = update_user_model(get_user_model(), extracted["patterns"])
                db_update_user_model(updated)
            print("[Aria-Learn] ep=" + str(episode_id)
                  + " patterns=" + str(len(extracted.get("patterns",[]))))
        except Exception as e:
            print("[Aria-Learn] Warning: " + str(e))
