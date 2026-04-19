"""
Web search for Aria using DuckDuckGo's free instant-answer API.

No API key needed. No account. Completely private.
Returns a list of result dicts: {title, url, snippet}

Aria uses this when she needs current information she doesn't have
in memory — news, documentation, facts that might have changed.
"""

import json
import urllib.request
import urllib.parse


def search(query: str, max_results: int = 5) -> list[dict]:
    """
    Search the web using DuckDuckGo. Returns up to max_results results.
    Each result has: title, url, snippet.
    """
    # DuckDuckGo's JSON API endpoint
    params = urllib.parse.urlencode({
        "q": query,
        "format": "json",
        "no_html": "1",
        "skip_disambig": "1",
    })
    url = f"https://api.duckduckgo.com/?{params}"

    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "PersonalAgent/1.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        results = []

        # DuckDuckGo returns several result types — we gather them all
        # RelatedTopics is the main result list
        for item in data.get("RelatedTopics", []):
            if isinstance(item, dict) and "Text" in item:
                results.append({
                    "title": item.get("Text", "")[:80],
                    "url": item.get("FirstURL", ""),
                    "snippet": item.get("Text", ""),
                })
            # Some results are nested under Topics
            elif isinstance(item, dict) and "Topics" in item:
                for sub in item["Topics"]:
                    if isinstance(sub, dict) and "Text" in sub:
                        results.append({
                            "title": sub.get("Text", "")[:80],
                            "url": sub.get("FirstURL", ""),
                            "snippet": sub.get("Text", ""),
                        })

        # Also grab the abstract (Wikipedia-style summary) if available
        if data.get("AbstractText"):
            results.insert(0, {
                "title": data.get("Heading", "Summary"),
                "url": data.get("AbstractURL", ""),
                "snippet": data.get("AbstractText", ""),
            })

        return results[:max_results]

    except Exception as e:
        return [{"title": "Search failed", "url": "", "snippet": str(e)}]


def format_for_prompt(results: list[dict]) -> str:
    """Format search results for injection into Aria's context."""
    if not results:
        return "No results found."
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}")
        lines.append(f"   {r['snippet'][:200]}")
        if r['url']:
            lines.append(f"   Source: {r['url']}")
    return "\n".join(lines)
