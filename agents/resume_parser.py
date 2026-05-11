"""
agents/resume_parser.py — Parses resume text into a structured CandidateProfile.

Uses Groq API (FREE) with Llama 3 — works in India, no credit card needed.
Get your free key at: https://console.groq.com
"""

import json
import os
from groq import Groq
from models import CandidateProfile

def _get_client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError("GROQ_API_KEY not set. Get a free key at: https://console.groq.com")
    return Groq(api_key=api_key)


SYSTEM_PROMPT = """You are an expert resume analyst. Extract structured information from resumes.
You must respond ONLY with a valid JSON object — no markdown, no preamble.

The JSON must match this exact schema:
{
  "name": "string (full name, or 'Unknown' if not found)",
  "email": "string or null",
  "skills": ["list of technical and soft skills"],
  "experience_years": 0.0,
  "domains": ["list of industries/domains worked in"],
  "education": "Highest qualification e.g. B.Tech Computer Science",
  "certifications": ["list of certifications"],
  "projects": ["list of notable project names or descriptions, max 5"],
  "communication_quality": "poor|adequate|excellent",
  "raw_text_summary": "2-sentence summary of this candidate"
}

Rules:
- If a field cannot be determined, use empty list or null.
- Be conservative with experience_years — count only paid work experience.
- Do NOT infer or invent information not present in the resume.
- communication_quality = assess the clarity and structure of the resume writing itself."""


def parse_resume(resume_text: str, file_name: str = "resume") -> CandidateProfile:
    """Parse resume text into a structured CandidateProfile."""
    client = _get_client()

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Parse this resume:\n\n{resume_text[:8000]}"}
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    raw_json = response.choices[0].message.content.strip()
    data = json.loads(raw_json)
    return CandidateProfile(**data)
