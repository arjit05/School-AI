"""
Personal Agent — entry point.

Run: python3 main.py

Commands during conversation:
  /memory    → show what the agent remembers about you
  /model     → show your current user model
  /patterns  → show extracted patterns
  /clear     → clear session history (not long-term memory)
  /quit      → exit
"""

import sys
import os

# Make sure imports resolve correctly
sys.path.insert(0, os.path.dirname(__file__))

from agent.agent import PersonalAgent
from memory.db import get_user_model, get_patterns, get_recent_episodes

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    RICH = True
    console = Console()
except ImportError:
    RICH = False


def print_welcome():
    if RICH:
        console.print(Panel(
            "[bold]Personal Agent v1[/bold]\n"
            "Runs on your machine. Learns who you are. Gets better every conversation.\n\n"
            "Commands: [dim]/memory  /model  /patterns  /clear  /quit[/dim]",
            border_style="green"
        ))
    else:
        print("=" * 60)
        print("Personal Agent v1 — fully local, learning over time")
        print("Commands: /memory  /model  /patterns  /clear  /quit")
        print("=" * 60)


def print_response(text: str):
    if RICH:
        console.print(Panel(text, border_style="blue", title="Agent"))
    else:
        print(f"\nAgent: {text}\n")


def show_memory():
    """Show recent episodes stored in memory."""
    recent = get_recent_episodes(limit=5)
    if not recent:
        print("No memories yet — have a few conversations first.")
        return
    if RICH:
        table = Table(title="Recent memories", show_lines=True)
        table.add_column("ID", width=4)
        table.add_column("Summary", width=50)
        table.add_column("When", width=20)
        for ep in recent:
            table.add_row(
                str(ep["id"]),
                ep.get("summary") or ep["user_msg"][:50],
                ep["timestamp"][:16]
            )
        console.print(table)
    else:
        for ep in recent:
            print(f"[{ep['id']}] {ep.get('summary') or ep['user_msg'][:60]}")


def show_model():
    """Show the current user model."""
    import json
    model = get_user_model()
    if RICH:
        console.print(Panel(json.dumps(model, indent=2), title="Your user model"))
    else:
        import json
        print(json.dumps(model, indent=2))


def show_patterns():
    """Show extracted patterns about the user."""
    patterns = get_patterns(limit=20)
    if not patterns:
        print("No patterns extracted yet.")
        return
    if RICH:
        table = Table(title="Learned patterns", show_lines=True)
        table.add_column("Type", width=12)
        table.add_column("Content", width=55)
        table.add_column("Conf", width=6)
        for p in patterns:
            table.add_row(p["type"], p["content"], f"{p['confidence']:.2f}")
        console.print(table)
    else:
        for p in patterns:
            print(f"[{p['type']}] {p['content']} ({p['confidence']:.2f})")


def main():
    print_welcome()
    agent = PersonalAgent()

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue

        if user_input == "/quit":
            print("Goodbye.")
            break
        elif user_input == "/memory":
            show_memory()
        elif user_input == "/model":
            show_model()
        elif user_input == "/patterns":
            show_patterns()
        elif user_input == "/clear":
            agent.conversation_history = []
            print("Session history cleared. Long-term memory intact.")
        else:
            print("\n[thinking...]\n")
            response = agent.respond(user_input)
            print_response(response)


if __name__ == "__main__":
    main()
