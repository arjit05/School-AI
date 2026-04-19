"""
Pattern extractor — learns about you from each conversation.

After every exchange, this module runs two LLM calls:
  1. Summarize the conversation into one sentence
  2. Extract typed facts: preferences, decisions, goals, emotions, habits

These extracted patterns feed the user model, which shapes future responses.
This is what makes the agent progressively smarter about who you are.
"""

from core.llm import extract_json, complete

SUMMARY_PROMPT = """Summarize this conversation exchange in one concise sentence.
Focus on what the user was trying to accomplish or understand.

User said: {user_msg}
Agent replied: {agent_reply}

Return only the one-sentence summary, nothing else."""


EXTRACTION_PROMPT = """Analyze this conversation and extract structured facts about the user.

User said: {user_msg}
Agent replied: {agent_reply}

Return ONLY a JSON object with this exact structure:
{{
  "topics": ["list of topics discussed"],
  "patterns": [
    {{
      "type": "preference|habit|decision|goal|emotion",
      "content": "specific observable fact about the user",
      "confidence": 0.5-1.0
    }}
  ]
}}

Rules:
- Only extract facts that are clearly evidenced in the conversation
- "preference" = something they like/dislike/want
- "habit" = something they do regularly or describe doing
- "decision" = a choice they made or are making
- "goal" = something they are working toward
- "emotion" = how they seemed to feel (frustrated, excited, tired etc.)
- Keep content specific and concrete, not vague
- If nothing clear is extractable, return empty lists

Return only the JSON, no other text."""


USER_MODEL_UPDATE_PROMPT = """You are updating a personal profile based on new information.

Current profile:
{current_model}

New patterns just learned:
{new_patterns}

Return an updated version of the profile as JSON, incorporating the new patterns.
Keep existing information unless directly contradicted. Add new information.
The profile must keep these exact keys:
  name, projects, preferences, thinking_style, goals, emotional_signals, last_updated

Return only the updated JSON object, nothing else."""


def summarize(user_msg: str, agent_reply: str) -> str:
    """Generate a one-sentence summary of a conversation exchange."""
    prompt = SUMMARY_PROMPT.format(user_msg=user_msg, agent_reply=agent_reply)
    try:
        return complete(prompt).strip()
    except Exception:
        # Fallback: just truncate the user message
        return user_msg[:100] + ("..." if len(user_msg) > 100 else "")


def extract_patterns(user_msg: str, agent_reply: str) -> dict:
    """
    Extract structured patterns from a conversation.
    Returns {"topics": [...], "patterns": [...]} or empty dicts on failure.
    """
    prompt = EXTRACTION_PROMPT.format(user_msg=user_msg, agent_reply=agent_reply)
    result = extract_json(prompt)
    if result and isinstance(result, dict):
        return result
    return {"topics": [], "patterns": []}


def update_user_model(current_model: dict, new_patterns: list) -> dict:
    """
    Merge new patterns into the existing user model.
    Returns the updated model dict.
    """
    import json
    if not new_patterns:
        return current_model

    prompt = USER_MODEL_UPDATE_PROMPT.format(
        current_model=json.dumps(current_model, indent=2),
        new_patterns=json.dumps(new_patterns, indent=2)
    )
    result = extract_json(prompt)
    if result and isinstance(result, dict):
        # Make sure required keys survive even if model omits them
        for key in ["name", "projects", "preferences", "thinking_style",
                    "goals", "emotional_signals", "last_updated"]:
            if key not in result:
                result[key] = current_model.get(key, [])
        return result
    # If LLM fails to return valid JSON, keep the current model unchanged
    return current_model
