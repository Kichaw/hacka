"""
app.py — Flask API for Behavioral Drift System
Endpoint: POST /analyze
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import json, os
from analyzer import run_analysis

app = Flask(__name__)
CORS(app)   # Allow frontend on any port to call this API

# ── Load sample data ─────────────────────────────────────────────────────────

DATA_PATH = os.path.join(os.path.dirname(__file__), "../Frontend/data/sample_users.json")

with open(DATA_PATH) as f:
    SAMPLE_DATA = json.load(f)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/users", methods=["GET"])
def get_users():
    """Return list of available synthetic users."""
    users = [{"id": u["id"], "label": u["label"]} for u in SAMPLE_DATA["users"]]
    return jsonify({"users": users})


@app.route("/analyze", methods=["POST"])
def analyze():
    """
    Analyze a sequence of posts.

    Request body (JSON):
      {
        "user_id": "user_B",          // optional: loads from sample data
        "posts": [                    // optional: custom posts array
          { "day": 1, "text": "..." },
          ...
        ]
      }

    Response:
      {
        "timeline": [...],
        "risk_scores": [10, 15, ...],
        "days": [1, 3, 6, ...],
        "overall_risk": "High",
        "escalation_point": { "index": 5, "delta": 18 },
        "explanation": "...",
        "intervention": { "level": "Active Support", "actions": [...] },
        "signals_summary": ["aggression", "isolation"]
      }
    """
    body = request.get_json(silent=True) or {}

    # Resolve posts
    posts = body.get("posts")

    if not posts and "user_id" in body:
        user = next((u for u in SAMPLE_DATA["users"] if u["id"] == body["user_id"]), None)
        if not user:
            return jsonify({"error": f"Unknown user_id: {body['user_id']}"}), 404
        posts = user["posts"]

    if not posts:
        return jsonify({"error": "Provide either 'user_id' or 'posts' in the request body."}), 400

    if len(posts) < 2:
        return jsonify({"error": "At least 2 posts are required for drift analysis."}), 400

    result = run_analysis(posts)
    return jsonify(result)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "behavioral-drift-api"})


# ── Run ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("🔍 Behavioral Drift API running at http://localhost:5000")
    app.run(debug=True, port=5000)
