#!/usr/bin/env python3
"""
Live terminal — watch Aria, Orion, and Teacher talk in real time.
Run in a separate terminal: python3 terminal.py
"""

import sys, os, json, time, threading, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime

# ANSI color codes
C = {
    "aria":    "\033[95m",   # purple
    "orion":   "\033[96m",   # cyan  
    "teacher": "\033[93m",   # yellow
    "pranav":  "\033[92m",   # green
    "system":  "\033[90m",   # gray
    "exam":    "\033[91m",   # red
    "reset":   "\033[0m",
    "bold":    "\033[1m",
}

LOG_FILE   = "data/school_log.jsonl"
PHASE_FILE = "data/current_phase.json"
PRANAV_MSG = "data/pranav_message.txt"
FORCE_EXAM = "data/force_exam.flag"

_last_pos  = 0
_stop      = threading.Event()


def c(text, agent):
    return C.get(agent.lower(), "\033[37m") + text + C["reset"]


def wrap(text, width=65, indent="     "):
    """Word-wrap text with a consistent indent."""
    lines = textwrap.wrap(text, width=width)
    return ("\n" + indent).join(lines) if lines else ""


def print_bubble(agent, text, ts=""):
    """Print one WhatsApp-style chat bubble."""
    if not text or not text.strip():
        return
    color_key = agent.lower()
    label  = C.get(color_key, "\033[37m") + C["bold"] + agent + C["reset"]
    time_s = C["system"] + (ts or datetime.now().strftime("%H:%M")) + C["reset"]
    indent = "     "
    wrapped = wrap(text.strip(), width=65, indent=indent)
    print(f"\n  {label}  {time_s}")
    # pipe character in agent color
    pipe = C.get(color_key, "\033[37m") + "│" + C["reset"]
    for line in wrapped.split("\n"):
        print(f"  {pipe} {line}")


def print_phase_header(phase, topic):
    phase_labels = {
        "morning_lesson":      ("MORNING LESSON",    "teacher"),
        "discussion":          ("DISCUSSION",         "system"),
        "exam":                ("EXAM TIME",          "exam"),
        "night_consolidation": ("NIGHT — CONSOLIDATING", "system"),
        "pranav_interaction":  ("PRANAV JOINED",      "pranav"),
    }
    label, color_key = phase_labels.get(phase, (phase.upper(), "system"))
    bar = c("━" * 56, color_key)
    print(f"\n{bar}")
    print(c(f"  {label}" + (f": {topic.upper()}" if topic else ""), color_key))
    print(bar)


def render_entry(entry):
    """Render one school log entry to the terminal."""
    phase = entry.get("phase", "")
    topic = entry.get("topic", "")
    ts    = entry.get("timestamp", "")
    ts_short = ts[11:16] if len(ts) >= 16 else datetime.now().strftime("%H:%M")

    if phase in ("morning_lesson", "discussion", "exam",
                 "night_consolidation", "pranav_interaction"):
        print_phase_header(phase, topic)

    if entry.get("teacher"):
        print_bubble("Teacher", entry["teacher"], ts_short)
    if entry.get("aria"):
        print_bubble("Aria",    entry["aria"],    ts_short)
    if entry.get("orion"):
        print_bubble("Orion",   entry["orion"],   ts_short)

    if phase == "discussion":
        if entry.get("aria_reacts"):
            print_bubble("Aria",  "↩ " + entry["aria_reacts"],  ts_short)
        if entry.get("orion_reacts"):
            print_bubble("Orion", "↩ " + entry["orion_reacts"], ts_short)

    if phase == "exam":
        qs = entry.get("questions", [])
        if qs:
            print(f"\n  {c('Questions:', 'exam')}")
            for i, q in enumerate(qs, 1):
                print(f"  {c(str(i)+'.', 'exam')} {q}")
        if entry.get("aria"):
            print_bubble("Aria",  entry["aria"],  ts_short)
        if entry.get("orion"):
            print_bubble("Orion", entry["orion"], ts_short)
        if entry.get("feedback"):
            print_bubble("Teacher", entry["feedback"], ts_short)

    if phase == "night_consolidation" and entry.get("summary"):
        print_bubble("All", entry["summary"], ts_short)

    if phase == "pranav_interaction":
        if entry.get("pranav"):
            print_bubble("Pranav", entry["pranav"], ts_short)
        if entry.get("synthesis"):
            print_bubble("Society", entry["synthesis"], ts_short)

    sys.stdout.flush()


def tail_log():
    """Background thread: tail the log file and render new entries."""
    global _last_pos
    os.makedirs("data", exist_ok=True)

    # Start from the end of the file so we only see new entries
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE) as f:
            f.seek(0, 2)
            _last_pos = f.tell()
    else:
        _last_pos = 0

    while not _stop.is_set():
        time.sleep(0.8)
        try:
            if not os.path.exists(LOG_FILE):
                continue
            with open(LOG_FILE) as f:
                f.seek(_last_pos)
                lines = f.readlines()
                _last_pos = f.tell()
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    render_entry(entry)
                except json.JSONDecodeError:
                    pass
        except Exception:
            pass


def heartbeat():
    """Show a subtle dot every 5 seconds so Pranav knows it's alive."""
    count = 0
    while not _stop.is_set():
        time.sleep(5)
        if count % 12 == 0:   # every minute
            phase = "idle"
            topic = ""
            try:
                with open(PHASE_FILE) as f:
                    d = json.load(f)
                    phase = d.get("phase", "idle")
                    topic = d.get("topic", "")
            except Exception:
                pass
            status = phase + (": " + topic if topic else "")
            print(c(f"\n  ◦ [{datetime.now().strftime('%H:%M')}] {status}", "system"),
                  flush=True)
        else:
            print(c("·", "system"), end="", flush=True)
        count += 1


def main():
    # Print welcome banner
    print(c(C["bold"] + "╔══════════════════════════════════════════════════╗", "teacher"))
    print(c(C["bold"] + "║   ARIA  ·  ORION  ·  TEACHER  —  Live Terminal  ║", "teacher"))
    print(c(C["bold"] + "╚══════════════════════════════════════════════════╝" + C["reset"], "teacher"))
    print()
    print(c("  Waiting for the classroom to start...", "system"))
    print(c("  Press Enter to join · /exam · /status · /quit", "system"))
    print()
    sys.stdout.flush()

    # Start background threads
    threading.Thread(target=tail_log,  daemon=True).start()
    threading.Thread(target=heartbeat, daemon=True).start()

    # Input loop — Pranav can join at any time
    try:
        while True:
            line = input()
            cmd  = line.strip().lower()

            if not line.strip():
                continue

            if cmd == "/quit":
                print(c("\n  Leaving. They keep learning without you.", "system"))
                _stop.set()
                break

            elif cmd == "/status":
                try:
                    with open(PHASE_FILE) as f:
                        d = json.load(f)
                    print(c(f"\n  Phase: {d.get('phase','idle')} | Topic: {d.get('topic','none')}", "system"))
                except Exception:
                    print(c("\n  Status unavailable — server may be starting.", "system"))

            elif cmd == "/exam":
                os.makedirs("data", exist_ok=True)
                with open(FORCE_EXAM, "w") as f:
                    f.write("1")
                print(c("\n  Exam requested — will trigger at next check.", "system"))

            else:
                # Pranav joins the conversation
                print_bubble("Pranav", line, datetime.now().strftime("%H:%M"))
                os.makedirs("data", exist_ok=True)
                with open(PRANAV_MSG, "w") as f:
                    f.write(line)
                print(c("  → sent to classroom...", "system"), flush=True)

    except (KeyboardInterrupt, EOFError):
        print(c("\n\n  Goodbye. They keep learning.", "system"))
        _stop.set()


if __name__ == "__main__":
    main()
