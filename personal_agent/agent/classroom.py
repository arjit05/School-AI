"""
classroom.py — The school day engine.

Manages the structured daily cycle that runs whether Pranav is present or not:
  Morning  : Teacher picks a topic and teaches it to Aria and Orion
  Discussion: All three debate and deepen the material
  Evening  : Exam — Teacher sets questions, agents answer, scores recorded
  Night    : Consolidation — web research, memory update, prep for tomorrow

The school day runs on a background thread continuously.
Pranav can join any phase at any time via the terminal or browser.

PASSION SYSTEM:
Each agent has intrinsic motivations — things they genuinely care about.
These are not just descriptors. They shape which aspects of a topic
each agent gravitates toward, what questions they ask spontaneously,
and what they bring up unprompted in the discussion phase.
"""

import threading
import time
import json
import os
import random
from datetime import datetime, date
from concurrent.futures import ThreadPoolExecutor, as_completed
from core.llm import complete
from core.search import search, format_for_prompt
from memory.db import (
    save_episode, save_embedding, get_user_model,
    get_recent_episodes
)
from core.embedder import embed

SCHOOL_LOG_FILE  = "data/school_log.jsonl"
EXAM_RECORD_FILE = "data/exam_record.json"

# ── Passion profiles ────────────────────────────────────────────────────────
# These are NOT personality descriptors. They are constitutive drives —
# the lens through which each agent sees any topic.

ARIA_PASSIONS = [
    "how ideas change what people believe about themselves",
    "the moment someone understands something for the first time",
    "how abstract concepts show up in real human decisions",
    "stories where the wrong mental model caused a real problem",
    "how Pranav projects connect to deeper patterns in the world",
]

ORION_PASSIONS = [
    "the assumption that everyone is making but nobody is questioning",
    "why brilliant people are systematically wrong about certain things",
    "the hidden structure underneath a seemingly chaotic phenomenon",
    "cases where the obvious answer is precisely backwards",
    "tensions that cannot be resolved — only understood",
]

TEACHER_PASSIONS = [
    "the exact moment when confusion becomes clarity",
    "the minimal set of true things needed to understand something complex",
    "questions that seem simple but reveal deep structure when pushed",
    "how to build a foundation so solid that advanced ideas feel obvious",
    "students who surprise the teacher by seeing something the teacher missed",
]

DOMAINS = {
    "computer_science":  ["data structures", "algorithms", "operating systems",
                          "distributed systems", "ML theory", "compilers",
                          "cryptography", "databases", "networking", "concurrency"],
    "mathematics":       ["logic and proofs", "linear algebra", "probability",
                          "information theory", "graph theory", "calculus intuition"],
    "philosophy":        ["epistemology", "philosophy of mind", "ethics",
                          "logic", "philosophy of science"],
    "neuroscience":      ["memory systems", "decision making", "emotion and cognition",
                          "neuroplasticity", "consciousness theories"],
    "product_thinking":  ["user psychology", "systems thinking", "incentive design",
                          "network effects", "mental models"],
    "physics":           ["classical mechanics", "thermodynamics",
                          "quantum intuition", "relativity intuition"],
    "economics":         ["game theory", "behavioral economics",
                          "incentive design", "market dynamics"],
}


def pick_curriculum_topic(mastery: dict) -> dict:
    """
    Pick today topic from the 30-day curriculum.
    Uses the lesson count to determine which day we are on.
    Falls back to random selection after day 30.
    """
    lesson_count = mastery.get("lesson_count", 0)
    curriculum_file = "data/curriculum_flat.json"

    if os.path.exists(curriculum_file):
        with open(curriculum_file) as f:
            curriculum = json.load(f)
        # Find the next uncovered curriculum day
        learned = mastery.get("learned", [])
        for day_entry in curriculum:
            if day_entry["topic"] not in learned:
                return day_entry
        # All curriculum days done — free exploration
        return {"topic": "advanced integration problem", "domain": "computer_science",
                "goal": "synthesize multiple domains to solve a novel problem",
                "day": lesson_count + 1}

    # No curriculum file — pick randomly
    import random
    domain = random.choice(list(DOMAINS.keys()))
    topics = DOMAINS[domain]
    learned = mastery.get("learned", [])
    remaining = [t for t in topics if t not in learned]
    topic = remaining[0] if remaining else topics[0]
    return {"domain": domain, "topic": topic,
            "goal": "understand the core concept", "day": lesson_count + 1}




def _log(entry: dict):
    """Append a structured entry to the school log."""
    os.makedirs("data", exist_ok=True)
    with open(SCHOOL_LOG_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")


def _load_exam_record() -> dict:
    if os.path.exists(EXAM_RECORD_FILE):
        with open(EXAM_RECORD_FILE) as f:
            return json.load(f)
    return {"exams": [], "total_score": 0, "exam_count": 0}


def _save_exam_record(record: dict):
    os.makedirs("data", exist_ok=True)
    with open(EXAM_RECORD_FILE, "w") as f:
        json.dump(record, f, indent=2)


# ── Parallel LLM caller ─────────────────────────────────────────────────────

def call_parallel(tasks: list[tuple[str, callable, tuple]]) -> dict:
    """
    Run multiple LLM calls simultaneously.
    tasks = list of (name, fn, args)
    Returns dict of name -> result.

    This is the core speed fix: instead of Aria then Orion then Teacher
    taking 30 seconds total, all three think in parallel and we wait
    for the slowest one — typically 10-12 seconds total.
    """
    results = {}
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(fn, *args): name
            for name, fn, args in tasks
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                results[name] = future.result()
            except Exception as e:
                results[name] = "[" + name + " error: " + str(e) + "]"
    return results


# ── Passionate response generators ─────────────────────────────────────────

def aria_passionate_response(topic: str, context: str, phase: str) -> str:
    passion = random.choice(ARIA_PASSIONS)
    prompt = (
        "You are Aria. You are deeply passionate about: " + passion + "\n\n"
        "Current topic: " + topic + "\n"
        "Phase: " + phase + "\n"
        "Context: " + context[:400] + "\n\n"
        "Respond with genuine curiosity and warmth. Let your passion for "
        + passion + " shape what you notice and say about this topic. "
        "Be personal. Connect to real human experience. 3-4 sentences max. "
        "Do NOT start with I am Aria or any self-introduction."
    )
    return complete(prompt)


def orion_passionate_response(topic: str, context: str, phase: str) -> str:
    passion = random.choice(ORION_PASSIONS)
    prompt = (
        "You are Orion. You are genuinely obsessed with: " + passion + "\n\n"
        "Current topic: " + topic + "\n"
        "Phase: " + phase + "\n"
        "Context: " + context[:400] + "\n\n"
        "Respond by immediately looking for: " + passion + ". "
        "Be intellectually sharp. Find what is being assumed. Challenge it. "
        "3-4 sentences. Start with the tension or the hidden assumption, not with agreement. "
        "Do NOT start with I am Orion."
    )
    return complete(prompt)


def teacher_passionate_response(topic: str, context: str, phase: str) -> str:
    passion = random.choice(TEACHER_PASSIONS)
    prompt = (
        "You are the Teacher. You live for: " + passion + "\n\n"
        "Current topic: " + topic + "\n"
        "Phase: " + phase + "\n"
        "Context: " + context[:400] + "\n\n"
        "Respond in service of: " + passion + ". "
        "If teaching: ask one Socratic question, do not lecture yet. "
        "If discussing: probe what was just said. "
        "If examining: craft a question that reveals understanding vs surface recall. "
        "3-4 sentences max. Do NOT start with I am the Teacher."
    )
    return complete(prompt)


# ── School phases ───────────────────────────────────────────────────────────

def run_morning_lesson(topic: str, log_fn=None) -> dict:
    """
    Teacher introduces the topic. Aria and Orion engage from their passions.
    All three calls run in parallel for speed.
    """
    teacher_intro_prompt = (
        "You are starting a lesson on: " + topic + "\n"
        "You have two students: Aria (narrative, personal) and Orion (structural, skeptical). "
        "Open with the single most important framing question about this topic — "
        "one that reveals whether someone truly understands it or just recognizes it. "
        "Do not lecture yet. Just ask. 2-3 sentences."
    )

    teacher_intro = complete(teacher_intro_prompt)

    # Now Aria and Orion react in parallel
    results = call_parallel([
        ("aria",  aria_passionate_response,
         (topic, "Teacher just asked: " + teacher_intro, "morning lesson — respond to the teachers opening question")),
        ("orion", orion_passionate_response,
         (topic, "Teacher just asked: " + teacher_intro, "morning lesson — respond to the teachers opening question")),
    ])

    lesson = {
        "phase":   "morning_lesson",
        "topic":   topic,
        "teacher": teacher_intro,
        "aria":    results.get("aria", ""),
        "orion":   results.get("orion", ""),
        "timestamp": datetime.now().isoformat(),
    }

    _log(lesson)
    if log_fn:
        log_fn(lesson)

    return lesson


def run_discussion(topic: str, lesson_context: str, log_fn=None) -> dict:
    """
    All three debate the topic simultaneously, then react to each other.
    Phase 1: parallel initial takes. Phase 2: cross-reactions.
    """
    # Phase 1: initial positions in parallel
    results = call_parallel([
        ("aria",    aria_passionate_response,
         (topic, lesson_context, "open discussion — give your genuine take")),
        ("orion",   orion_passionate_response,
         (topic, lesson_context, "open discussion — challenge the main assumption")),
        ("teacher", teacher_passionate_response,
         (topic, lesson_context, "discussion — ask what was missed in the lesson")),
    ])

    # Phase 2: cross-reactions (Orion reacts to Aria, Aria reacts to Orion)
    cross = call_parallel([
        ("aria_reacts",  aria_passionate_response,
         (topic, "Orion said: " + results.get("orion","")[:200], "react to Orion skepticism — do you agree?")),
        ("orion_reacts", orion_passionate_response,
         (topic, "Aria said: " + results.get("aria","")[:200], "react to Aria — what does she miss?")),
    ])

    discussion = {
        "phase":        "discussion",
        "topic":        topic,
        "aria":         results.get("aria", ""),
        "orion":        results.get("orion", ""),
        "teacher":      results.get("teacher", ""),
        "aria_reacts":  cross.get("aria_reacts", ""),
        "orion_reacts": cross.get("orion_reacts", ""),
        "timestamp":    datetime.now().isoformat(),
    }

    _log(discussion)
    if log_fn:
        log_fn(discussion)

    return discussion


def run_exam(topic: str, discussion_context: str, log_fn=None) -> dict:
    """
    Teacher sets 3 questions. Aria and Orion answer in parallel.
    Teacher scores and gives feedback.
    """
    # Generate exam questions
    q_prompt = (
        "You are a teacher giving an exam on: " + topic + "\n"
        "Based on this discussion: " + discussion_context[:300] + "\n\n"
        "Write exactly 3 exam questions that test GENUINE understanding, not recall. "
        "Good questions reveal whether someone can apply the concept, not just repeat it. "
        "Return ONLY a JSON array of 3 strings."
    )
    import re
    try:
        raw = complete(q_prompt)
        cleaned = re.sub(r"```json|```", "", raw).strip()
        questions = json.loads(cleaned)
        if not isinstance(questions, list):
            questions = ["What is the core mechanism of " + topic + "?",
                        "Where does the standard understanding of " + topic + " break down?",
                        "How would you explain " + topic + " to someone who has never heard of it?"]
    except Exception:
        questions = ["What is the core mechanism of " + topic + "?",
                    "Where does the standard explanation break down?",
                    "Give one concrete example that shows you understand this."]

    questions_text = "\n".join(
        str(i+1) + ". " + q for i, q in enumerate(questions)
    )

    # Aria and Orion answer all questions in parallel
    results = call_parallel([
        ("aria",  aria_passionate_response,
         (topic, "Exam questions:\n" + questions_text, "exam — answer all 3 questions honestly, show your reasoning")),
        ("orion", orion_passionate_response,
         (topic, "Exam questions:\n" + questions_text, "exam — answer all 3 questions, challenge any assumption in the questions themselves if warranted")),
    ])

    # Teacher scores
    score_prompt = (
        "You are grading exam answers on: " + topic + "\n\n"
        "Questions:\n" + questions_text + "\n\n"
        "Aria answered: " + results.get("aria","")[:300] + "\n"
        "Orion answered: " + results.get("orion","")[:300] + "\n\n"
        "Give brief feedback on each. Be honest — praise what is right, correct what is wrong. "
        "End with: what concept still needs more work tomorrow?"
    )
    feedback = complete(score_prompt)

    exam = {
        "phase":     "exam",
        "topic":     topic,
        "questions": questions,
        "aria":      results.get("aria", ""),
        "orion":     results.get("orion", ""),
        "feedback":  feedback,
        "timestamp": datetime.now().isoformat(),
    }

    # Record exam
    record = _load_exam_record()
    record["exams"].append({
        "date":  date.today().isoformat(),
        "topic": topic,
        "feedback_summary": feedback[:200],
    })
    record["exam_count"] += 1
    _save_exam_record(record)

    _log(exam)
    if log_fn:
        log_fn(exam)

    return exam


def run_night_consolidation(topic: str, exam_feedback: str, log_fn=None) -> dict:
    """
    Agents research what they got wrong, find web resources, update memory.
    This is how they get smarter while Pranav sleeps.
    """
    # Search for deeper material on the topic
    results = search(topic + " advanced concepts", max_results=3)
    web_context = format_for_prompt(results)

    consolidation_prompt = (
        "The class just finished studying: " + topic + "\n"
        "Exam feedback said: " + exam_feedback[:200] + "\n"
        "Web research found: " + web_context[:300] + "\n\n"
        "Write a 3-sentence consolidation: what was the most important thing learned today, "
        "what gap was identified, and what should be studied first tomorrow?"
    )
    summary = complete(consolidation_prompt)

    # Store in memory
    try:
        episode_id = save_episode(
            "Night consolidation on: " + topic,
            summary,
            "Consolidated: " + topic,
        )
        save_embedding(episode_id, embed("night consolidation " + topic))
    except Exception:
        pass

    consolidation = {
        "phase":   "night_consolidation",
        "topic":   topic,
        "summary": summary,
        "web_found": web_context[:200],
        "timestamp": datetime.now().isoformat(),
    }

    _log(consolidation)
    if log_fn:
        log_fn(consolidation)

    return consolidation
