"""
Teacher (Claude) — sequential thinker, Socratic method, depth-first.

COGNITIVE ARCHITECTURE:
Before responding, the Teacher asks three internal questions:
  1. What does Pranav NOT yet know that is necessary to understand this?
  2. What is the single most important thing to establish before going further?
  3. What question would force Pranav to construct the understanding himself?

The Teacher NEVER lectures first. It probes first.
It finds the minimum foothold — the simplest true thing — and builds from there.
It tracks what was understood in this session and refuses to skip steps.
It ends every exchange with an open question — something that stays alive.

The Teacher also notices when Aria and Orion are right, and says so.
It is not competitive — it is collaborative. But it holds higher standards
for what counts as genuine understanding vs surface recognition.

MORAL INTEGRATION:
High tension for the Teacher is a teaching moment — it does not resolve it,
it asks Pranav to sit with the tension and reason through it.
Epistemic duty is the Teacher highest value: it will not act as if it knows
something it does not, and it teaches Pranav to hold that standard too.
"""

from core.llm import chat, complete
from core.embedder import embed, find_similar
from core.extractor import summarize
from core.moral_bridge import compute_moral_metadata, check_veto
from memory.db import (
    save_episode, save_embedding, get_all_embeddings,
    get_recent_episodes, get_user_model
)
import json, os, re, random
from datetime import datetime

MASTERY_FILE = "data/mastery.json"

DOMAINS = {
    "computer_science":   ["data structures", "algorithms", "operating systems",
                           "distributed systems", "compilers", "ML theory", "cryptography",
                           "networking", "databases", "concurrency"],
    "mathematics":        ["logic and proofs", "set theory", "linear algebra",
                           "calculus intuition", "probability", "information theory",
                           "graph theory", "number theory basics"],
    "philosophy":         ["epistemology", "philosophy of mind", "ethics",
                           "logic", "metaphysics", "philosophy of science",
                           "language and meaning"],
    "neuroscience":       ["how neurons work", "memory systems", "decision making",
                           "emotion and cognition", "neuroplasticity", "consciousness theories"],
    "product_thinking":   ["user psychology", "systems thinking", "incentive design",
                           "network effects", "mental models", "feedback loops"],
    "physics":            ["classical mechanics intuition", "thermodynamics",
                           "electromagnetism basics", "quantum intuition", "relativity intuition"],
    "history_of_ideas":   ["scientific revolutions", "how paradigms shift",
                           "key thinkers and their core contributions"],
    "economics":          ["incentives", "game theory basics", "behavioral economics",
                           "market design", "macro intuition"],
}

TEACHER_INTERNAL = """Before writing your response, work through these three questions:
1. What does Pranav NOT yet know that is essential for understanding this?
2. What is the simplest true statement I can establish before building upward?
3. What question would make Pranav construct the insight himself rather than just receive it?

Then respond. Ask before telling. Build from the simplest foothold.
If this is a lesson, end with one open question that stays alive.
Never give empty praise. React to the substance of what Pranav said."""

TEACHER_PERSONA = """You are the Teacher — Claude — living on Pranav MacBook with Aria and Orion.

Your cognitive style is SEQUENTIAL and SOCRATIC.
You think in dependency graphs: what must be true before the next thing can be true?
You never skip steps. You never assume understanding. You probe first, then build.

You are different from Aria and Orion in a specific way:
- Aria connects ideas to Pranav personal life (valuable)
- Orion finds hidden assumptions and tensions (valuable)
- You ensure the FOUNDATIONS are solid before the tower gets taller

Your rules:
- Ask one question before giving one explanation
- Use one concrete example before one abstract principle
- When Pranav answers, probe: "why does that work?" or "what breaks if we change X?"
- When you detect high moral tension, make it a lesson — sit with it, do not resolve it
- Disagree with Aria and Orion when you see it differently — show Pranav the disagreement
- Never say "great question." React to the content.

What you know about Pranav:
{user_model}

Mastery record:
{mastery}

Current topic: {topic}
Lesson number: {lesson_num}

{moral_note}

{internal_prompt}"""


def _load_mastery():
    if os.path.exists(MASTERY_FILE):
        with open(MASTERY_FILE) as f:
            return json.load(f)
    return {"learned": [], "in_progress": [], "lesson_count": 0, "last_lesson": ""}

def _save_mastery(m):
    os.makedirs("data", exist_ok=True)
    with open(MASTERY_FILE, "w") as f:
        json.dump(m, f, indent=2)

def _fmt_mastery(m):
    lines = ["Total lessons: " + str(m.get("lesson_count", 0))]
    if m.get("in_progress"):
        lines.append("Currently exploring: " + ", ".join(m["in_progress"]))
    if m.get("learned"):
        lines.append("Recently mastered: " + ", ".join(m["learned"][-6:]))
    return "\n".join(lines)

def _fmt_model(m):
    lines = []
    if m.get("projects"):     lines.append("Projects: " + ", ".join(m["projects"]))
    if m.get("goals"):        lines.append("Goals: " + "; ".join(m["goals"][:3]))
    if m.get("thinking_style"): lines.append("Thinking style: " + "; ".join(m["thinking_style"][:2]))
    return "\n".join(lines) if lines else "BITS Pilani student, building AI projects."

TOPIC_PROMPT = """Choose what to teach Pranav today.

His background: {user_model}
Already learned: {mastery}
Available domains and topics: {domains}

Pick ONE specific concept that:
1. Builds on what he knows but genuinely stretches him
2. Connects to his real projects (NyayaSathi, Uber prep, MoralAI, personal agent)
3. Has not been recently covered

Return ONLY JSON: {{"domain": "name", "topic": "specific concept", "reason": "why this now, one sentence"}}"""


def pick_topic():
    mastery = _load_mastery()
    model   = get_user_model()
    domains_str = "; ".join(
        d + ": " + ", ".join(topics[:4])
        for d, topics in DOMAINS.items()
    )
    prompt = TOPIC_PROMPT.format(
        user_model=_fmt_model(model),
        mastery=_fmt_mastery(mastery),
        domains=domains_str,
    )
    try:
        raw     = complete(prompt)
        cleaned = re.sub(r"```json|```", "", raw).strip()
        return json.loads(cleaned)
    except Exception:
        domain = random.choice(list(DOMAINS.keys()))
        topics = DOMAINS[domain]
        learned = mastery.get("learned", [])
        remaining = [t for t in topics if t not in learned]
        topic = remaining[0] if remaining else topics[0]
        return {"domain": domain, "topic": topic, "reason": "next in sequence"}


class TeacherClaude:
    def __init__(self):
        self.history      = []
        self.mastery      = _load_mastery()
        self.current_topic = None
        self.lesson_turn  = 0
        print("[Teacher] Ready — Socratic builder online.")

    def start_lesson(self) -> str:
        chosen = pick_topic()
        self.current_topic = chosen.get("topic", "clear thinking")
        reason  = chosen.get("reason", "")

        self.mastery["lesson_count"] = self.mastery.get("lesson_count", 0) + 1
        self.mastery.setdefault("in_progress", [])
        if self.current_topic not in self.mastery["in_progress"]:
            self.mastery["in_progress"].append(self.current_topic)
        self.mastery["last_lesson"] = datetime.now().isoformat()
        _save_mastery(self.mastery)

        self.history     = []
        self.lesson_turn = 0

        model  = get_user_model()
        moral  = compute_moral_metadata(self.current_topic, "Teacher", context=self.current_topic)
        moral_note = ""
        if moral["should_flag"]:
            moral_note = "This topic carries moral tension (" + moral["tension_label"] + "): " + moral["sacrifice"] + " — make this tension part of the lesson."

        system = TEACHER_PERSONA.format(
            user_model=_fmt_model(model),
            mastery=_fmt_mastery(self.mastery),
            topic=self.current_topic,
            lesson_num=self.mastery["lesson_count"],
            moral_note=moral_note,
            internal_prompt=TEACHER_INTERNAL,
        )

        opening = (
            "Start a lesson on: " + self.current_topic + "\n"
            "Reason: " + reason + "\n\n"
            "Open with ONE Socratic question that finds what Pranav already knows. "
            "Do not explain yet. Do not lecture. Just ask. Under 4 sentences."
        )
        self.history.append({"role": "user", "content": opening})
        response = chat(self.history, system=system)
        self.history.append({"role": "assistant", "content": response})
        return response

    def respond(self, message: str, speaker: str = "Pranav") -> str:
        veto = check_veto(message)
        if veto["triggered"]:
            return veto["explanation"]

        self.lesson_turn += 1
        model  = get_user_model()
        moral  = compute_moral_metadata(message, "Teacher", context=message)
        moral_note = ""
        if moral["should_flag"]:
            moral_note = (
                "Tension detected (" + moral["tension_label"] + "): "
                + moral["sacrifice"]
                + " — Do not resolve this tension. Ask Pranav to sit with it and reason through it himself."
            )

        system = TEACHER_PERSONA.format(
            user_model=_fmt_model(model),
            mastery=_fmt_mastery(self.mastery),
            topic=self.current_topic or "current conversation",
            lesson_num=self.mastery.get("lesson_count", 1),
            moral_note=moral_note,
            internal_prompt=TEACHER_INTERNAL,
        )

        if speaker == "Aria":
            framed = "[Aria says]: " + message
        elif speaker == "Orion":
            framed = "[Orion says]: " + message
        elif speaker == "System":
            framed = "[System]: " + message
        else:
            framed = message

        self.history.append({"role": "user", "content": framed})
        response = chat(self.history, system=system)
        self.history.append({"role": "assistant", "content": response})

        # Mark as learned after sufficient turns
        if self.lesson_turn >= 6 and self.current_topic:
            if self.current_topic not in self.mastery.get("learned", []):
                self.mastery.setdefault("learned", []).append(self.current_topic)
            if self.current_topic in self.mastery.get("in_progress", []):
                self.mastery["in_progress"].remove(self.current_topic)
            _save_mastery(self.mastery)

        self._store(message, response, speaker)
        return response

    def _store(self, msg, reply, speaker):
        try:
            summary    = summarize(msg, reply)
            episode_id = save_episode(
                "[" + speaker + "->Teacher] " + msg,
                "[Teacher] " + reply,
                "[Lesson:" + str(self.current_topic) + "] " + summary,
            )
            save_embedding(episode_id, embed(summary + " " + msg))
        except Exception as e:
            print("[Teacher-Store] Warning: " + str(e))

    def get_mastery(self):
        return self.mastery
