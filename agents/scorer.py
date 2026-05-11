"""
agents/scorer.py — Scores a candidate against the JD using the 5-dimension rubric.

Uses Groq API (FREE) with Llama 3 — works in India, no credit card needed.
Get your free key at: https://console.groq.com
"""

import json
import os
from groq import Groq
from models import JobRequirements, CandidateProfile, CandidateScorecard, DimensionScore

def _get_client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError("GROQ_API_KEY not set. Get a free key at: https://console.groq.com")
    return Groq(api_key=api_key)


SYSTEM_PROMPT = """You are a senior HR evaluator. Score a candidate against job requirements using a 5-dimension rubric.
You must respond ONLY with a valid JSON object — no markdown, no explanation.

SCORING RUBRIC:
- Skills Match (30%):        0-3=less than 30% overlap | 4-6=50-70% overlap | 7-10=more than 85% match
- Experience Relevance (25%):0-3=unrelated domain | 4-6=adjacent domain | 7-10=exact domain and seniority
- Education & Certs (15%):   0-3=below minimum | 4-6=meets minimum | 7-10=exceeds plus extra certs
- Project/Portfolio (20%):   0-3=no evidence | 4-6=1-2 generic projects | 7-10=strong relevant portfolio
- Communication (10%):       0-3=poor structure | 4-6=adequate | 7-10=crisp and impactful

Respond with this exact JSON structure:
{
  "scores": [
    {"dimension": "Skills Match",          "score": 0, "weight": 0.30, "justification": "one sentence"},
    {"dimension": "Experience Relevance",   "score": 0, "weight": 0.25, "justification": "one sentence"},
    {"dimension": "Education & Certs",      "score": 0, "weight": 0.15, "justification": "one sentence"},
    {"dimension": "Project / Portfolio",    "score": 0, "weight": 0.20, "justification": "one sentence"},
    {"dimension": "Communication Quality",  "score": 0, "weight": 0.10, "justification": "one sentence"}
  ],
  "overall_summary": "2-3 sentences summarising candidate fit."
}

Rules:
- Scores MUST be integers 0 through 10.
- Justifications must reference specific evidence from the data provided."""


def score_candidate(
    jd: JobRequirements,
    profile: CandidateProfile,
    file_name: str,
) -> CandidateScorecard:
    """Score a candidate against the JD and return a full scorecard."""
    client = _get_client()

    user_message = f"""Score this candidate:

JOB REQUIREMENTS:
Title: {jd.title}
Required Skills: {", ".join(jd.required_skills)}
Preferred Skills: {", ".join(jd.preferred_skills)}
Min Experience: {jd.min_experience_years} years
Education: {jd.education}
Domain: {jd.domain}
Seniority: {jd.seniority}
Certifications: {", ".join(jd.certifications) if jd.certifications else "None"}

CANDIDATE PROFILE:
Name: {profile.name}
Skills: {", ".join(profile.skills)}
Experience: {profile.experience_years} years
Domains: {", ".join(profile.domains)}
Education: {profile.education}
Certifications: {", ".join(profile.certifications) if profile.certifications else "None"}
Projects: {"; ".join(profile.projects[:5]) if profile.projects else "None"}
Communication Quality: {profile.communication_quality}
Summary: {profile.raw_text_summary}"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    raw_json = response.choices[0].message.content.strip()
    data = json.loads(raw_json)

    # Build DimensionScore objects and compute weighted total
    dim_scores = []
    weighted_total = 0.0
    for s in data["scores"]:
        ds = DimensionScore(
            dimension=s["dimension"],
            score=float(s["score"]),
            weight=s["weight"],
            justification=s["justification"],
        )
        dim_scores.append(ds)
        weighted_total += ds.score * ds.weight

    weighted_total = round(weighted_total, 2)

    # Derive recommendation from score (never trust LLM for this)
    if weighted_total >= 7.0:
        rec = "hire"
    elif weighted_total >= 5.0:
        rec = "maybe"
    else:
        rec = "no-hire"

    return CandidateScorecard(
        candidate_name=profile.name,
        file_name=file_name,
        scores=dim_scores,
        weighted_total=weighted_total,
        recommendation=rec,
        overall_summary=data.get("overall_summary", ""),
        candidate_skills=profile.skills,
    )
