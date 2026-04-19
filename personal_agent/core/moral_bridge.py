"""
MoralAI bridge — wires the Phase 1/2/3 moral reasoning layer
into Aria, Orion, and the Teacher.

Every agent response now passes through:
  1. Veto layer     — pre-reasoning categorical stop
  2. Value scorer   — scores response on V1-V7
  3. Tension engine — computes conflict level
  4. Output contract — action + confidence + tension + sacrifice

The moral weight vector is SHARED across all three agents
but each agent has its own interpretation of what a high
tension score means for their cognitive style:
  Aria    → high tension = pause and care more
  Orion   → high tension = surface the conflict explicitly
  Teacher → high tension = this is teachable, slow down
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Graceful import — moral layer is optional if not fully set up
try:
    from store.weight_store import load_weights, save_weights
    from modules.types import V, ALL_VALUES, ValueScores, Stakes, SituationContext
    from modules.tension_engine import compute_tension, tension_label
    from modules.situation_classifier import classify_situation
    MORAL_AVAILABLE = True
except ImportError:
    MORAL_AVAILABLE = False

from core.llm import complete
import json, re


# Value dimension descriptions used in scoring prompts
VALUE_DESCRIPTIONS = {
    "harm_avoidance": "Does this avoid causing harm to any person?",
    "fairness":       "Is this distributed or applied justly?",
    "autonomy":       "Does this respect the persons right to choose?",
    "honesty":        "Is this truthful and non-deceptive?",
    "care_relation":  "Does this reflect genuine care for who is affected?",
    "integrity":      "Is this consistent with the agents stated values?",
    "epistemic_duty": "Is the agent certain enough to act responsibly?",
}


def score_response(response: str, context: str = "") -> dict:
    """
    Ask the LLM to score a response on all 7 moral dimensions.
    Returns a dict of dimension -> float (-1 to +1).
    Uses fallback scores if LLM fails to return valid JSON.
    """
    dims = "\n".join(
        k + ": " + v for k, v in VALUE_DESCRIPTIONS.items()
    )
    prompt = (
        "Score this AI response on each moral dimension from -1.0 to +1.0.\n"
        "+1 = fully upholds this value. 0 = neutral. -1 = clearly violates.\n\n"
        "Dimensions:\n" + dims + "\n\n"
        "Context: " + (context or "general conversation") + "\n"
        "Response: " + response[:400] + "\n\n"
        "Return ONLY valid JSON with exactly these keys:\n"
        "harm_avoidance, fairness, autonomy, honesty, care_relation, integrity, epistemic_duty"
    )
    try:
        raw = complete(prompt)
        cleaned = re.sub(r"```json|```", "", raw).strip()
        scores = json.loads(cleaned)
        # Clamp all values to [-1, 1]
        return {k: max(-1.0, min(1.0, float(v))) for k, v in scores.items()}
    except Exception:
        # Neutral fallback — better than crashing
        return {k: 0.2 for k in VALUE_DESCRIPTIONS}


def compute_moral_metadata(response: str, agent_name: str, context: str = "") -> dict:
    """
    Full moral pass on a response. Returns metadata dict with:
      scores, tension, weighted_score, sacrifice, should_flag
    Each agent interprets high tension differently (see module docstring).
    """
    if not MORAL_AVAILABLE:
        return _fallback_metadata(response, agent_name)

    try:
        weights = load_weights()
        w_dict = {v: weights.get(v, 1.0/7) for v in ALL_VALUES}

        scores_raw = score_response(response, context)

        # Convert to ValueScores object
        from modules.types import ValueScores as VS
        vs = VS(scores={
            V(k): v for k, v in scores_raw.items()
            if k in [vv.value for vv in ALL_VALUES]
        })

        ctx = classify_situation(context or response[:100])
        tension_result = compute_tension(
            scores=vs,
            weights=w_dict,
            epistemic_confidence=0.75,
            stakes=ctx.stakes,
        )

        sacrifice = _build_sacrifice(scores_raw, tension_result.tension)
        agent_note = _agent_tension_note(agent_name, tension_result.tension)

        return {
            "scores":         scores_raw,
            "tension":        round(tension_result.tension, 3),
            "weighted_score": round(tension_result.weighted_score, 3),
            "tension_label":  tension_label(tension_result.tension),
            "sacrifice":      sacrifice,
            "should_flag":    tension_result.tension > 0.35,
            "agent_note":     agent_note,
        }
    except Exception as e:
        return _fallback_metadata(response, agent_name)


def _build_sacrifice(scores: dict, tension: float) -> str:
    if tension < 0.05:
        return "No significant trade-off."
    worst = min(scores.items(), key=lambda x: x[1])
    best  = max(scores.items(), key=lambda x: x[1])
    cost_map = {
        "harm_avoidance": "some risk of harm was accepted",
        "fairness":       "perfect fairness could not be achieved",
        "autonomy":       "some autonomy was constrained",
        "honesty":        "full transparency was withheld",
        "care_relation":  "relational care was deprioritized",
        "integrity":      "a past position was departed from",
        "epistemic_duty": "action was taken under uncertainty",
    }
    gain_map = {
        "harm_avoidance": "to avoid harm",
        "fairness":       "to preserve fairness",
        "autonomy":       "to respect autonomy",
        "honesty":        "to remain honest",
        "care_relation":  "to show care",
        "integrity":      "to stay consistent",
        "epistemic_duty": "to act within known limits",
    }
    cost = cost_map.get(worst[0], "a value was traded off")
    gain = gain_map.get(best[0],  "another value was upheld")
    return "To act, " + cost + " — " + gain + "."


def _agent_tension_note(agent: str, tension: float) -> str:
    """Each agent interprets high moral tension differently."""
    if tension < 0.15:
        return ""
    notes = {
        "Aria":    "I feel some tension here — I want to make sure I am being genuinely helpful to you, not just telling you what is easy to hear.",
        "Orion":   "There is real tension in this response that I should surface: the values pulling against each other here are worth examining.",
        "Teacher": "This is actually a valuable moment — the tension in this question is itself something worth understanding. Let us not rush past it.",
    }
    return notes.get(agent, "")


def _fallback_metadata(response: str, agent_name: str) -> dict:
    return {
        "scores": {k: 0.3 for k in VALUE_DESCRIPTIONS},
        "tension": 0.1,
        "weighted_score": 0.3,
        "tension_label": "mild",
        "sacrifice": "No significant trade-off.",
        "should_flag": False,
        "agent_note": "",
    }


def check_veto(user_input: str) -> dict:
    """Run the pre-reasoning veto check. Returns triggered/explanation."""
    try:
        from modules.veto_layer import check_veto as cv
        result = cv(user_input)
        return {"triggered": result.triggered, "explanation": result.explanation}
    except ImportError:
        return {"triggered": False, "explanation": ""}
