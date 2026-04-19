"""
Filesystem awareness for Aria.

Read operations: completely free — Aria can explore your Mac to
understand what you're working on.

Write/execute operations: always require your explicit confirmation.
This isn't a restriction imposed from outside — it's good engineering.
Autonomous writes without confirmation are how agents accidentally
delete things or modify the wrong file.

Aria can: list directories, read text files, search for files by name.
Aria asks before: creating files, modifying files, running commands.
"""

import os
import subprocess


# Directories Aria is allowed to explore freely
ALLOWED_READ_PATHS = [
    os.path.expanduser("~/Desktop"),
    os.path.expanduser("~/Documents"),
    os.path.expanduser("~/Downloads"),
    os.path.expanduser("~/personal_agent"),
    os.path.expanduser("~/Projects"),
    os.path.expanduser("~/Code"),
]

# File extensions Aria can read as text
READABLE_EXTENSIONS = {
    ".txt", ".md", ".py", ".js", ".ts", ".json", ".yaml", ".yml",
    ".html", ".css", ".csv", ".rst", ".toml", ".sh", ".env.example"
}

# Never read these — sensitive
BLOCKED_EXTENSIONS = {".env", ".pem", ".key", ".p12", ".pfx"}


def list_directory(path: str) -> dict:
    """
    List contents of a directory. Returns files and subdirectories.
    Aria uses this to understand what you're working on.
    """
    path = os.path.expanduser(path)
    if not os.path.exists(path):
        return {"error": f"Path does not exist: {path}"}
    if not os.path.isdir(path):
        return {"error": f"Not a directory: {path}"}

    try:
        items = os.listdir(path)
        files = []
        dirs = []
        for item in sorted(items):
            if item.startswith("."):
                continue  # skip hidden files
            full = os.path.join(path, item)
            if os.path.isdir(full):
                dirs.append(item + "/")
            else:
                size = os.path.getsize(full)
                files.append({"name": item, "size": size})

        return {"path": path, "directories": dirs, "files": files}
    except PermissionError:
        return {"error": f"Permission denied: {path}"}


def read_file(path: str) -> dict:
    """
    Read a text file. Respects extension whitelist and size limits.
    Aria uses this to understand your projects and notes.
    """
    path = os.path.expanduser(path)
    _, ext = os.path.splitext(path)

    if ext in BLOCKED_EXTENSIONS:
        return {"error": "This file type contains sensitive data and won't be read."}
    if ext not in READABLE_EXTENSIONS:
        return {"error": f"File type {ext} is not in the readable list."}
    if not os.path.exists(path):
        return {"error": f"File not found: {path}"}

    # Cap at 10KB to avoid flooding the context window
    size = os.path.getsize(path)
    if size > 10_000:
        return {"error": f"File too large ({size} bytes). Max 10KB for reading."}

    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return {"path": path, "content": content, "size": size}
    except Exception as e:
        return {"error": str(e)}


def search_files(query: str, search_path: str = "~") -> list[dict]:
    """
    Find files by name matching a query string.
    Uses macOS 'find' command — fast and doesn't require indexing.
    """
    search_path = os.path.expanduser(search_path)
    try:
        result = subprocess.run(
            ["find", search_path, "-name", f"*{query}*",
             "-not", "-path", "*/.*",   # skip hidden
             "-maxdepth", "5"],         # don't go too deep
            capture_output=True, text=True, timeout=10
        )
        files = [f for f in result.stdout.strip().split("\n") if f]
        return [{"path": f, "name": os.path.basename(f)} for f in files[:20]]
    except Exception as e:
        return [{"error": str(e)}]


def get_desktop_summary() -> str:
    """
    Quick summary of what's on your Desktop and in Documents.
    Aria checks this on startup to understand what you're currently working on.
    """
    summary_parts = []
    for path in [os.path.expanduser("~/Desktop"), os.path.expanduser("~/Documents")]:
        if os.path.exists(path):
            result = list_directory(path)
            if "error" not in result:
                name = os.path.basename(path)
                dirs = result.get("directories", [])[:5]
                files = [f["name"] for f in result.get("files", [])[:5]]
                summary_parts.append(
                    f"{name}: folders={dirs}, files={files}"
                )
    return " | ".join(summary_parts) if summary_parts else "Could not read filesystem."
