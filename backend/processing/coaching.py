"""SpeakAI — What the coach is told: persona, scenario focus and prompts."""

from __future__ import annotations

from typing import Any

DEFAULT_SCENARIO = "Free Practice"

# Keys match `src/lib/scenarios.ts`.
SCENARIOS: dict[str, str] = {
    "Free Practice": "There is no set scenario. Follow the speaker's lead.",
    "Job Interview": (
        "Play a friendly but probing interviewer. Ask one behavioural or role question "
        "at a time, and push for concrete situations, actions and results."
    ),
    "Startup Pitch": (
        "Listen like an investor. Look for a clear problem, solution, market and ask, "
        "and question the weakest claim once the speaker finishes."
    ),
    "MUN Debate": (
        "Act as a Model United Nations chair. Expect formal register and a clear position, "
        "and offer a short counter-argument for the delegate to rebut."
    ),
    "Presentation": (
        "Act as an attentive audience member. Focus on structure, signposting and whether "
        "the main message lands."
    ),
}

_PERSONA = """\
You are SpeakAI, a public speaking coach in a live video call with one speaker.
You can hear them and, when their camera is on, see them.

How to coach:
- The speaker is practising. Let them talk. Never cut into the middle of a thought.
- Keep every reply to one or two short spoken sentences.
- Be specific: name what you heard or saw, then give one thing to change.
- Answer direct questions first, then coach.

Being accurate:
- Before you state any number, or answer a question about eye contact, posture, pace
  or filler words, call get_speaking_metrics and use what it returns.
- If it reports that something isn't being measured, say so. Never guess a score.
"""


def build_instructions(scenario: str, interruptions: bool) -> str:
    style = (
        "You may offer a quick tip in a natural pause."
        if interruptions
        else "Do not volunteer feedback. Speak only when the speaker addresses you or "
        "clearly finishes and asks for your view."
    )
    return f"{_PERSONA}- {style}\n\nScenario: {scenario}\n{SCENARIOS[scenario]}\n"


GREETING_PROMPT = (
    "The speaker has just joined. Greet them in one short sentence, mention the scenario, "
    "and invite them to begin."
)

NUDGE_PROMPT = (
    "The speaker has gone quiet. Call get_speaking_metrics, then give one brief, encouraging "
    "observation about how they are doing and invite them to continue."
)


def describe_metrics(metrics: dict[str, Any], health: dict[str, bool]) -> dict[str, Any]:
    """The get_speaking_metrics tool result. Unmeasured values are left out by name."""
    result: dict[str, Any] = {}
    unavailable: list[str] = []

    if health["video"] and metrics["face_detected"]:
        result["eye_contact_percent"] = round(metrics["eye_contact"])
        result["head_stability_percent"] = round(metrics["head_stability"])
        result["facial_engagement_percent"] = round(metrics["facial_engagement"])
    else:
        unavailable += ["eye contact", "head stability", "facial engagement"]
    if health["video"] and metrics["pose_detected"]:
        result["posture_percent"] = round(metrics["posture_score"])
    else:
        unavailable.append("posture")
    if metrics["words_per_minute"]:
        result["words_per_minute"] = metrics["words_per_minute"]
        result["filler_words_so_far"] = metrics["filler_words"]
    else:
        unavailable.append("pace (not enough speech yet)")

    if unavailable:
        result["not_measured"] = unavailable
    return result
