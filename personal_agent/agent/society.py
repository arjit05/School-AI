"""
Society — three agents living and learning together continuously.

The school day runs whether Pranav is present or not.
When Pranav is away, the agents teach each other, debate, take exams,
and do night consolidation. When Pranav arrives, he joins the live session.

PARALLEL EXECUTION throughout — all three agents think simultaneously.
Response time = longest single call (not sum of all three).
"""

import threading
import time
import json
import os
import random
from datetime import datetime, date
from concurrent.futures import ThreadPoolExecutor, as_completed

from agent.classroom import (
    run_morning_lesson, run_discussion, run_exam,
    run_night_consolidation, call_parallel,
    aria_passionate_response, orion_passionate_response, teacher_passionate_response,
    DOMAINS, _log
)
from agent.aria     import Aria
from agent.orion    import Orion
from agent.teacher  import TeacherClaude
from memory.db      import get_user_model, get_recent_episodes
from core.llm       import complete

PHASE_FILE    = "data/current_phase.json"
PRANAV_MSG    = "data/pranav_message.txt"
FORCE_EXAM    = "data/force_exam.flag"

# School day timing (seconds) — adjust these to taste
LESSON_DURATION     = 60    # 10 minutes of teaching
DISCUSSION_DURATION = 45    # 8 minutes of debate
EXAM_DELAY          = 30    # 5 minutes after discussion
NIGHT_DURATION      = 90    # 15 minutes of consolidation


def _set_phase(phase: str, topic: str = ""):
    os.makedirs("data", exist_ok=True)
    with open(PHASE_FILE, "w") as f:
        json.dump({"phase": phase, "topic": topic,
                   "timestamp": datetime.now().isoformat()}, f)


def _pick_topic(mastery: dict) -> str:
    """Pick today topic from the 30-day curriculum, then free exploration."""
    import json as _json
    curriculum_file = "data/curriculum_flat.json"
    learned = mastery.get("learned", [])

    if os.path.exists(curriculum_file):
        with open(curriculum_file) as f:
            curriculum = _json.load(f)
        for day_entry in curriculum:
            if day_entry["topic"] not in learned:
                topic = day_entry["topic"]
                goal  = day_entry.get("goal","")
                day   = day_entry.get("day", 0)
                print("[Curriculum] Day " + str(day) + ": " + topic)
                print("[Curriculum] Goal: " + goal)
                return topic

    # Past day 30 — free exploration
    all_topics = [t for topics in DOMAINS.values() for t in topics]
    unlearned  = [t for t in all_topics if t not in learned]
    candidates = unlearned if unlearned else all_topics
    return random.choice(candidates[:20])


class Society:

    def __init__(self):
        self.aria    = Aria()
        self.orion   = Orion()
        self.teacher = TeacherClaude()

        self._running          = False
        self._last_interaction = time.time()
        self._dialogue_log     = []
        self._current_phase    = "idle"
        self._current_topic    = None
        self._live_log         = []   # recent entries for browser dashboard

        print("[Society] All three agents are home. School day will begin shortly.")

    # ── Public interface ──────────────────────────────────────────────────────

    def respond(self, user_message: str) -> dict:
        """
        Pranav sends a message. All three respond in PARALLEL.
        Total time = slowest single response, not sum of three.
        """
        self._last_interaction = time.time()
        topic = self._current_topic or "the current conversation"

        # Check for veto first (fast, synchronous)
        from core.moral_bridge import check_veto
        veto = check_veto(user_message)
        if veto["triggered"]:
            return {
                "response": veto["explanation"],
                "aria": "", "orion": "", "teacher": "",
                "mode": "veto",
            }

        # Detect mode
        lower = user_message.lower()
        phase = "discuss"
        if any(w in lower for w in ["teach", "explain", "what is", "how does", "learn about"]):
            phase = "teach"
        elif any(w in lower for w in ["exam", "test me", "quiz"]):
            phase = "exam"

        context = "Pranav says: " + user_message

        # All three respond in parallel
        results = call_parallel([
            ("aria",    aria_passionate_response,    (topic, context, phase)),
            ("orion",   orion_passionate_response,   (topic, context, phase)),
            ("teacher", teacher_passionate_response, (topic, context, phase)),
        ])

        # Synthesis — preserves disagreement
        synthesis = self._synthesize(
            user_message,
            results.get("aria",""),
            results.get("orion",""),
            results.get("teacher",""),
        )

        entry = {
            "phase":     "pranav_interaction",
            "topic":     topic,
            "pranav":    user_message,
            "aria":      results.get("aria",""),
            "orion":     results.get("orion",""),
            "teacher":   results.get("teacher",""),
            "synthesis": synthesis,
            "timestamp": datetime.now().isoformat(),
        }
        _log(entry)
        self._live_log.append(entry)
        if len(self._live_log) > 50:
            self._live_log = self._live_log[-50:]

        return {
            "response": synthesis,
            "aria":     results.get("aria",""),
            "orion":    results.get("orion",""),
            "teacher":  results.get("teacher",""),
            "mode":     phase,
        }

    def start_lesson(self) -> dict:
        """Pranav requests a lesson. Triggers the morning lesson phase."""
        topic = _pick_topic(self.teacher.get_mastery())
        self._current_topic = topic
        lesson = run_morning_lesson(topic, log_fn=self._live_log.append)
        return {
            "response":        lesson["teacher"],
            "aria_thought":    lesson["aria"],
            "orion_thought":   lesson["orion"],
            "teacher_thought": lesson["teacher"],
            "topic":           topic,
            "mode":            "teach",
        }

    def get_dialogue_log(self, limit: int = 5) -> list:
        return self._live_log[-limit:]

    def get_mastery(self) -> dict:
        return self.teacher.get_mastery()

    # ── Continuous background school day ──────────────────────────────────────

    def start_background_dialogue(self):
        """
        Start the school day loop. Runs continuously whether Pranav is present or not.
        Each cycle: lesson → discussion → exam → night consolidation → repeat.
        """
        self._running = True
        t = threading.Thread(target=self._school_day_loop, daemon=True)
        t.start()
        print("[Society] School day started. Aria, Orion, and Teacher are learning continuously.")

    def stop_background_dialogue(self):
        self._running = False

    def _school_day_loop(self):
        """The continuous learning loop. Runs forever in background."""
        while self._running:
            mastery = self.teacher.get_mastery()
            topic   = _pick_topic(mastery)
            self._current_topic = topic

            print("\n[School] New topic: " + topic)

            # ── Morning lesson ─────────────────────────────────────────────
            _set_phase("morning_lesson", topic)
            lesson = run_morning_lesson(topic, log_fn=self._on_school_event)
            self._check_pranav_joins(lesson)
            time.sleep(LESSON_DURATION)

            # ── Discussion ─────────────────────────────────────────────────
            _set_phase("discussion", topic)
            lesson_context = lesson.get("teacher","") + " " + lesson.get("aria","")
            discussion = run_discussion(topic, lesson_context, log_fn=self._on_school_event)
            self._check_pranav_joins(discussion)
            time.sleep(DISCUSSION_DURATION)

            # ── Exam ───────────────────────────────────────────────────────
            _set_phase("exam", topic)
            disc_context = discussion.get("aria","") + " " + discussion.get("orion","")
            exam = run_exam(topic, disc_context, log_fn=self._on_school_event)
            self._check_pranav_joins(exam)
            time.sleep(EXAM_DELAY)

            # ── Night consolidation ────────────────────────────────────────
            _set_phase("night_consolidation", topic)
            feedback = exam.get("feedback","")
            consolidation = run_night_consolidation(topic, feedback, log_fn=self._on_school_event)
            self._on_school_event(consolidation)

            # Update mastery
            mastery = self.teacher.get_mastery()
            mastery.setdefault("learned", [])
            if topic not in mastery["learned"]:
                mastery["learned"].append(topic)
                mastery["lesson_count"] = mastery.get("lesson_count", 0) + 1
            from agent.teacher import _save_mastery
            _save_mastery(mastery)

            _set_phase("idle")
            print("[School] Cycle complete: " + topic + ". Resting before next topic.")
            time.sleep(NIGHT_DURATION)

    def _on_school_event(self, entry: dict):
        """Called whenever the school day produces a new event."""
        self._live_log.append(entry)
        if len(self._live_log) > 100:
            self._live_log = self._live_log[-100:]

    def _check_pranav_joins(self, current_entry: dict):
        """Check if Pranav left a message via the terminal interface."""
        if not os.path.exists(PRANAV_MSG):
            return
        try:
            with open(PRANAV_MSG) as f:
                msg = f.read().strip()
            os.remove(PRANAV_MSG)
            if msg:
                print("\n[Pranav joins] " + msg)
                result = self.respond(msg)
                print("[Society responds] " + result["response"][:200])
        except Exception:
            pass

    def _synthesize(self, question: str, aria: str, orion: str, teacher: str) -> str:
        """
        Merge three perspectives. Preserve disagreements explicitly.
        If they agree, clean synthesis. If they disagree, name the split.
        """
        prompt = (
            "Three agents responded to: " + repr(question[:200]) + "\n\n"
            "Aria (personal, narrative): " + aria[:250] + "\n"
            "Orion (structural, skeptical): " + orion[:250] + "\n"
            "Teacher (Socratic, foundational): " + teacher[:250] + "\n\n"
            "Write a synthesis for Pranav. Rules:\n"
            "1. If they agree — one clean response\n"
            "2. If they disagree — explicitly say so: name both positions\n"
            "3. End with the most important open question\n"
            "Be direct. Under 150 words."
        )
        try:
            return complete(prompt)
        except Exception:
            return aria
