"""
agents/jd_parser.py — Parses a Job Description into structured requirements.

Uses Groq API (FREE) with Llama 3 — works in India, no credit card needed.
Get your free key at: https://console.groq.com
"""

import json
import os
from groq import Groq
from models import JobRequirements

def _get_client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "GROQ_API_KEY not set. Get a free key at: https://console.groq.com"
        )
    return Groq(api_key=api_key)


SYSTEM_PROMPT = """You are an expert HR analyst. Extract structured requirements from job descriptions.
You must respond ONLY with a valid JSON object — no markdown, no explanation, no preamble.

The JSON must match this exact schema:
{
  "title": "string",
  "required_skills": ["skill1", "skill2"],
  "preferred_skills": ["skill1"],
  "min_experience_years": 0,
  "education": "string",
  "certifications": ["string"],
  "domain": "string",
  "seniority": "junior|mid|senior|lead"
}

Rules:
- Extract ONLY what is explicitly stated. Do NOT invent requirements.
- Skills should be atomic (e.g. "Python" not "Python programming skills").
- If a field is not mentioned, use an empty list or 0."""


def parse_jd(jd_text: str) -> JobRequirements:
    """Parse a job description into a structured JobRequirements object."""
    client = _get_client()

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Parse this job description:\n\n{jd_text[:8000]}"}
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    raw_json = response.choices[0].message.content.strip()
    data = json.loads(raw_json)
    return JobRequirements(**data)
