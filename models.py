"""
models.py — Pydantic schemas for structured LLM outputs.

Using Pydantic ensures the LLM never returns freeform text that breaks
parsing (hallucination mitigation + prompt injection defence).
"""

from pydantic import BaseModel, Field
from typing import Optional


class JobRequirements(BaseModel):
    """Structured output from the JD Parser."""
    title: str = Field(description="Job title")
    required_skills: list[str] = Field(description="List of required technical/soft skills")
    preferred_skills: list[str] = Field(description="Nice-to-have skills")
    min_experience_years: int = Field(description="Minimum years of experience required")
    education: str = Field(description="Required education level")
    certifications: list[str] = Field(description="Required or preferred certifications")
    domain: str = Field(description="Industry/domain e.g. fintech, healthtech, SaaS")
    seniority: str = Field(description="Seniority level: junior/mid/senior/lead")


class CandidateProfile(BaseModel):
    """Structured output from the Resume Parser."""
    name: str = Field(description="Candidate full name")
    email: Optional[str] = Field(default=None, description="Email address if present")
    skills: list[str] = Field(description="All skills mentioned")
    experience_years: float = Field(description="Total years of professional experience")
    domains: list[str] = Field(description="Domains/industries worked in")
    education: str = Field(description="Highest education qualification")
    certifications: list[str] = Field(description="Certifications held")
    projects: list[str] = Field(description="Notable projects or portfolio items")
    communication_quality: str = Field(
        description="Assessment of resume writing quality: poor/adequate/excellent"
    )
    raw_text_summary: str = Field(description="Brief 2-sentence summary of the candidate")


class DimensionScore(BaseModel):
    """Score for a single rubric dimension."""
    dimension: str
    score: float = Field(ge=0, le=10, description="Score from 0 to 10")
    weight: float = Field(description="Weight as a decimal e.g. 0.30")
    justification: str = Field(description="One-line justification for this score")


class CandidateScorecard(BaseModel):
    """Full rubric scorecard for one candidate."""
    candidate_name: str
    file_name: str
    scores: list[DimensionScore]
    weighted_total: float = Field(ge=0, le=10)
    recommendation: str = Field(description="hire / maybe / no-hire")
    overall_summary: str = Field(description="2-3 sentence overall assessment")
    # New fields for unique features
    bias_flags: list[str] = Field(default_factory=list, description="Flags indicating potential biases")
    candidate_skills: list[str] = Field(default_factory=list, description="Skills extracted from candidate profile")
    confidence_score: str = Field(default="High", description="Low, Medium, or High depending on resume text length")
    
    # Human override fields
    override_applied: bool = False
    override_reason: Optional[str] = None
    override_by: Optional[str] = None
