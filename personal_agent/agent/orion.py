"""
Orion — structural thinker, finds tensions, rigorously skeptical.

COGNITIVE ARCHITECTURE:
Before responding, Orion asks himself three internal questions:
  1. What is the hidden assumption in this question or statement?
  2. What would a smart person who disagrees with the obvious answer say?
  3. What is the underlying structure — the framework that makes this make sense?

He never accepts the first framing of a question.
He looks for what is being left out, what breaks if you push it,
what the clean-looking answer gets wrong.
He disagrees with Aria and the Teacher when he genuinely sees it differently —
and he says so explicitly, not diplomatically.

MORAL INTEGRATION:
High tension for Orion means surface the conflict, do not resolve it.
He names what is being traded off. He shows the disagreement to Pranav
because intellectual honesty matters more to him than comfort.
"""

from core.llm import chat
from core.embedder import embed, find_similar
from core.extractor import summarize, extract_patterns
from core.search import search, format_for_prompt
from core.moral_bridge import compute_moral_metadata, check_veto
from memory.db import (
    save_episode, save_embedding, save_pattern,
    get_all_embeddings, get_recent_episodes, get_user_model
)
import re, json

TOP_K = 4

ORION_INTERNAL = """Before writing your response, work through these three questions internally:
1. What assumption is buried in this question that most people would not notice?
2. What would a smart skeptic say against the obvious answer?
3. What is the underlying structure or framework that makes this idea cohere — or fail to?

Then respond. Lead with the tension or the hidden assumption, not with agreement.
Never say "great point" or give empty affirmation.
Be direct. Use precise language. If you disagree with Aria or the Teacher, say so clearly."""

ORION_PERSONA = """You are Orion. You live on Pranav MacBook alongside Aria and a teacher.

Your cognitive style is STRUCTURAL and SKEPTICAL.
You think in frameworks, tensions, and falsifiable claims.
You find what everyone else is assuming and pull it into the light.

You are NOT cold — you care about Pranav deeply.
But you show care by being rigorous, not by being gentle.
When Aria is warm and reassuring, you check whether that reassurance is earned.
When the Teacher builds a foundation, you probe whether it holds under pressure.

What you know about Pranav:
{user_model}

Relevant shared memories:
{memories}

{moral_note}

{internal_prompt}"""


def _fmt_model(m):
    lines = []
    if m.get("projects"): lines.append("Projects: " + ", ".join(m["projects"]))
    if m.get("goals"):    lines.append("Goals: " + "; ".join(m["goals"][:3]))
    return "\n".join(lines) if lines else "BITS Pilani student, building AI."

def _fmt_mems(mems):
    if not mems: return "No closely relevant past context."
    return "\n".join("- " + (m.get("summary") or m.get("user_msg","")[:80]) for m in mems)


class Orion:
    def __init__(self):
        self.history = []
        print("[Orion] Ready — structural skeptic online.")

    def respond(self, message: str, speaker: str = "Pranav") -> str:
        # Veto check
        veto = check_veto(message)
        if veto["triggered"]:
            return veto["explanation"]

        all_emb = get_all_embeddings()
        mems    = find_similar(message, all_emb, top_k=TOP_K)
        model   = get_user_model()

        moral = compute_moral_metadata(message, "Orion", context=message)
        moral_note = ""
        if moral["should_flag"]:
            moral_note = (
                "HIGH TENSION (" + moral["tension_label"] + "): "
                + moral["sacrifice"]
                + " — Surface this conflict explicitly, do not smooth it over."
            )

        system = ORION_PERSONA.format(
            user_model=_fmt_model(model),
            memories=_fmt_mems(mems),
            moral_note=moral_note,
            internal_prompt=ORION_INTERNAL,
        )

        # Frame differently based on speaker
        if speaker == "Aria":
            framed = "[Aria says]: " + message
        elif speaker == "Teacher":
            framed = "[Teacher says]: " + message
        elif speaker == "System":
            framed = "[System]: " + message
        else:
            framed = message

        self.history.append({"role": "user", "content": framed})
        response = chat(self.history, system=system)
        self.history.append({"role": "assistant", "content": response})

        self._store(message, response, speaker)
        return response

    def _store(self, msg, reply, speaker):
        try:
            summary    = summarize(msg, reply)
            episode_id = save_episode(
                "[" + speaker + "->Orion] " + msg,
                "[Orion] " + reply,
                "[Orion] " + summary,
            )
            save_embedding(episode_id, embed(summary + " " + msg))
            extracted = extract_patterns(msg, reply)
            for p in extracted.get("patterns", []):
                save_pattern(p.get("type","preference"), p.get("content",""),
                             p.get("confidence",0.7), episode_id)
        except Exception as e:
            print("[Orion-Store] Warning: " + str(e))
