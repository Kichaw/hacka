"""
analyzer.py — Behavioral Drift Analysis Engine
Handles: sentiment, toxicity, risk scoring, escalation detection
"""

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# ── Keyword Banks ────────────────────────────────────────────────────────────

AGGRESSION_KEYWORDS = [
    "hate", "furious", "rage", "angry", "kill", "destroy", "attack",
    "stupid", "idiot", "loser", "worthless", "disgusting", "violent",
    "threat", "revenge", "punish", "moron", "pathetic", "useless"
]

ISOLATION_KEYWORDS = [
    "nobody", "alone", "no one", "abandoned", "isolated", "withdrawn",
    "don't need anyone", "keeping to myself", "staying away", "cut off",
    "don't belong", "invisible", "ignored", "lonely", "rejected", "done with people"
]

HOPELESSNESS_KEYWORDS = [
    "pointless", "hopeless", "no point", "don't care", "give up",
    "nothing matters", "see no point", "done trying", "can't anymore",
    "don't see the point", "not worth it", "empty", "numb", "broken"
]

TOXIC_ECHO_KEYWORDS = [
    "everyone is fake", "nobody cares", "people are rotten", "world is broken",
    "all the same", "can't trust anyone", "they're all", "wake up",
    "sheeple", "deserve it", "the truth is", "they want you to"
]

# ── Analyzer ─────────────────────────────────────────────────────────────────

vader = SentimentIntensityAnalyzer()


def keyword_score(text: str, keywords: list[str]) -> float:
    """Return a 0–1 score based on keyword matches found in text."""
    text_lower = text.lower()
    hits = sum(1 for kw in keywords if kw in text_lower)
    return min(hits / 3.0, 1.0)   # cap at 1.0 (3+ hits = max)


def analyze_post(text: str) -> dict:
    """
    Analyze a single post. Returns:
      - sentiment_score   (0–100, lower = more negative)
      - aggression        (0–100)
      - isolation         (0–100)
      - hopelessness      (0–100)
      - echo_chamber      (0–100)
      - risk_score        (0–100)
      - signals           (list of triggered behavioral signals)
    """
    # VADER compound: -1 (very negative) → +1 (very positive)
    vs = vader.polarity_scores(text)
    compound = vs["compound"]
    # Normalize: -1→100 (bad), 0→50 (neutral), +1→0 (good)
    sentiment_danger = round((1 - compound) / 2 * 100)

    aggression   = round(keyword_score(text, AGGRESSION_KEYWORDS)   * 100)
    isolation    = round(keyword_score(text, ISOLATION_KEYWORDS)     * 100)
    hopelessness = round(keyword_score(text, HOPELESSNESS_KEYWORDS)  * 100)
    echo_chamber = round(keyword_score(text, TOXIC_ECHO_KEYWORDS)    * 100)

    # Weighted risk formula
    risk = (
        sentiment_danger * 0.30 +
        aggression       * 0.30 +
        isolation        * 0.20 +
        hopelessness     * 0.15 +
        echo_chamber     * 0.05
    )
    risk = round(min(max(risk, 0), 100))

    # Collect notable signals
    signals = []
    if aggression   >= 30: signals.append("aggressive language")
    if isolation    >= 30: signals.append("social isolation")
    if hopelessness >= 30: signals.append("hopelessness")
    if echo_chamber >= 30: signals.append("toxic framing")
    if compound < -0.5:    signals.append("strongly negative sentiment")

    return {
        "sentiment_danger": sentiment_danger,
        "aggression":       aggression,
        "isolation":        isolation,
        "hopelessness":     hopelessness,
        "echo_chamber":     echo_chamber,
        "risk_score":       risk,
        "signals":          signals,
        "vader_compound":   round(compound, 3)
    }


def detect_escalation(risk_scores: list[int], threshold: float = 15.0) -> dict | None:
    """
    Find the first index where risk jumps by `threshold` points in one step
    OR where a sustained upward trend is detected over 3+ consecutive posts.
    Returns { index, day, delta } or None.
    """
    # Single-step spike
    for i in range(1, len(risk_scores)):
        delta = risk_scores[i] - risk_scores[i - 1]
        if delta >= threshold:
            return {"index": i, "delta": round(delta)}

    # Sustained 3-step upward trend
    for i in range(2, len(risk_scores)):
        if risk_scores[i] > risk_scores[i-1] > risk_scores[i-2]:
            total = risk_scores[i] - risk_scores[i-2]
            if total >= 10:
                return {"index": i, "delta": round(total)}

    return None


def overall_risk_level(risk_scores: list[int]) -> str:
    avg  = sum(risk_scores) / len(risk_scores)
    peak = max(risk_scores)
    if peak >= 70 or avg >= 55:
        return "High"
    if peak >= 45 or avg >= 35:
        return "Medium"
    return "Low"


def generate_explanation(posts_analysis: list[dict], escalation: dict | None,
                         risk_level: str, posts: list[dict]) -> str:
    """Produce a readable natural-language summary of behavioral drift."""
    n = len(posts_analysis)
    first_risk = posts_analysis[0]["risk_score"]
    last_risk  = posts_analysis[-1]["risk_score"]
    delta      = last_risk - first_risk

    # Collect all unique signals across all posts
    all_signals = []
    for pa in posts_analysis:
        all_signals.extend(pa["signals"])
    unique_signals = list(dict.fromkeys(all_signals))  # preserve order, dedupe

    # Base narrative
    if delta > 25:
        trend = f"a significant escalation (+{delta} points) over the observed period"
    elif delta > 10:
        trend = f"a gradual upward drift (+{delta} points) in risk indicators"
    elif delta < -10:
        trend = f"a positive improvement (−{abs(delta)} points) over time"
    else:
        trend = "a relatively stable behavioral pattern"

    lines = [f"The analysis detected {trend}."]

    if unique_signals:
        sig_str = ", ".join(unique_signals)
        lines.append(f"Key signals observed: {sig_str}.")

    if escalation:
        ep_day = posts[escalation["index"]]["day"]
        lines.append(
            f"A notable escalation point was identified around Day {ep_day}, "
            f"where the risk score increased by {escalation['delta']} points."
        )

    if risk_level == "High":
        lines.append(
            "The overall risk level is HIGH. Patterns suggest increasing hostility, "
            "possible social withdrawal, and negative cognitive framing."
        )
    elif risk_level == "Medium":
        lines.append(
            "The overall risk level is MEDIUM. Some concerning patterns are present "
            "but have not reached a critical threshold."
        )
    else:
        lines.append(
            "The overall risk level is LOW. No significant behavioral drift detected."
        )

    return " ".join(lines)


def suggest_intervention(risk_level: str, signals: list[str]) -> dict:
    """Return tiered intervention suggestions."""
    base = {
        "Low": {
            "level":   "Monitor",
            "color":   "green",
            "actions": [
                "Continue passive monitoring of behavioral trends.",
                "No immediate action required.",
                "Re-evaluate if patterns change in the next observation window."
            ]
        },
        "Medium": {
            "level":   "Soft Outreach",
            "color":   "amber",
            "actions": [
                "Flag account for increased monitoring frequency.",
                "Consider non-intrusive community engagement nudge.",
                "Review recent posts manually for context."
            ]
        },
        "High": {
            "level":   "Active Support",
            "color":   "red",
            "actions": [
                "Escalate to human reviewer immediately.",
                "Consider proactive well-being resource suggestion.",
                "Do NOT automate any punitive action — human judgment required.",
                "Anonymized pattern logged for further analysis."
            ]
        }
    }
    rec = base[risk_level].copy()

    # Contextual add-ons
    if "social isolation" in signals:
        rec["actions"].append("Isolation signals detected — consider community reconnection resources.")
    if "hopelessness" in signals:
        rec["actions"].append("Hopelessness markers present — mental health support resources may be appropriate.")

    return rec


# ── Main Entry Point ─────────────────────────────────────────────────────────

def run_analysis(posts: list[dict]) -> dict:
    """
    Full pipeline. `posts` = list of { day: int, text: str }.
    Returns the complete analysis payload.
    """
    posts_sorted = sorted(posts, key=lambda p: p["day"])

    posts_analysis = [analyze_post(p["text"]) for p in posts_sorted]
    risk_scores    = [pa["risk_score"] for pa in posts_analysis]
    escalation     = detect_escalation(risk_scores)
    risk_level     = overall_risk_level(risk_scores)
    explanation    = generate_explanation(posts_analysis, escalation, risk_level, posts_sorted)

    all_signals = []
    for pa in posts_analysis:
        all_signals.extend(pa["signals"])
    unique_signals = list(dict.fromkeys(all_signals))

    intervention = suggest_intervention(risk_level, unique_signals)

    # Per-post output
    timeline = []
    for i, (post, pa) in enumerate(zip(posts_sorted, posts_analysis)):
        timeline.append({
            "day":        post["day"],
            "text":       post["text"],
            "risk_score": pa["risk_score"],
            "signals":    pa["signals"],
            "breakdown": {
                "sentiment":    pa["sentiment_danger"],
                "aggression":   pa["aggression"],
                "isolation":    pa["isolation"],
                "hopelessness": pa["hopelessness"],
                "echo_chamber": pa["echo_chamber"]
            },
            "is_escalation_point": (escalation is not None and escalation["index"] == i)
        })

    return {
        "timeline":          timeline,
        "risk_scores":       risk_scores,
        "days":              [p["day"] for p in posts_sorted],
        "overall_risk":      risk_level,
        "escalation_point":  escalation,
        "explanation":       explanation,
        "intervention":      intervention,
        "signals_summary":   unique_signals
    }
