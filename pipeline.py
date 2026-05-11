"""
pipeline.py — Orchestrates the full HR shortlisting workflow.

Flow:
  1. Parse JD
  2. For each resume: extract text → parse profile → score
  3. Sort candidates by weighted_total descending
  4. Return list of CandidateScorecards (ready for UI or report generation)
"""

import os
import logging
from dotenv import load_dotenv
from models import JobRequirements, CandidateScorecard
from utils.extractor import extract_text
from agents.jd_parser import parse_jd
from agents.resume_parser import parse_resume
from agents.scorer import score_candidate

load_dotenv()  # Loads GROQ_API_KEY from .env

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def detect_bias_markers(resume_text: str) -> list[str]:
    """Flag potential bias-inducing information found in resume."""
    import re
    flags = []
    if re.search(r'\b(he|she|his|her|him)\b', resume_text, re.IGNORECASE):
        flags.append("⚠️ Gender pronouns detected — consider blind screening")
    if re.search(r'\b(19|20)\d{2}\b', resume_text):
        flags.append("⚠️ Year found — age may be inferable")
    if re.search(r'(photo|photograph|dob|date of birth|marital)', resume_text, re.IGNORECASE):
        flags.append("⚠️ Personal details found (photo/DOB/marital status)")
    return flags


def run_pipeline(
    jd_text: str,
    resume_files: list[str],
    progress_callback=None,
) -> tuple[JobRequirements, list[CandidateScorecard]]:
    """
    Run the full shortlisting pipeline.

    Args:
        jd_text: Raw text of the job description.
        resume_files: List of file paths to resume PDFs/DOCXs/JSONs.
        progress_callback: Optional callable(step: str, pct: float) for UI progress bars.

    Returns:
        (JobRequirements, sorted list of CandidateScorecards)
    """
    def _progress(step: str, pct: float):
        logger.info(f"[{pct:.0%}] {step}")
        if progress_callback:
            progress_callback(step, pct)

    # ── Step 1: Parse JD ───────────────────────────────────────────────────
    _progress("Parsing Job Description...", 0.05)
    jd = parse_jd(jd_text)
    logger.info(f"JD parsed: {jd.title} | {len(jd.required_skills)} required skills")

    # ── Step 2: Process each resume ───────────────────────────────────────
    scorecards: list[CandidateScorecard] = []
    n = len(resume_files)

    for idx, file_path in enumerate(resume_files):
        file_name = os.path.basename(file_path)
        base_pct = 0.10 + (idx / n) * 0.75

        try:
            _progress(f"Extracting text from {file_name}...", base_pct)
            text = extract_text(file_path)
            
            # Confidence calculation based on word count
            word_count = len(text.split())
            if word_count < 200:
                confidence = "Low (<200 words)"
            elif word_count < 400:
                confidence = "Medium"
            else:
                confidence = "High"
                
            # Bias detection
            bias_flags = detect_bias_markers(text)

            _progress(f"Parsing profile: {file_name}...", base_pct + 0.08)
            profile = parse_resume(text, file_name)
            logger.info(f"  → {profile.name} | {profile.experience_years}y exp | {len(profile.skills)} skills")

            _progress(f"Scoring {profile.name}...", base_pct + 0.18)
            scorecard = score_candidate(jd, profile, file_name)
            
            # Add unique features to scorecard
            scorecard.confidence_score = confidence
            scorecard.bias_flags = bias_flags
            
            logger.info(f"  → Score: {scorecard.weighted_total}/10 | {scorecard.recommendation}")

            scorecards.append(scorecard)

        except Exception as e:
            logger.error(f"Failed to process {file_name}: {e}")
            # Continue with remaining resumes rather than crashing the whole run

    # ── Step 3: Rank ───────────────────────────────────────────────────────
    _progress("Ranking candidates...", 0.90)
    scorecards.sort(key=lambda s: s.weighted_total, reverse=True)

    _progress("Done!", 1.0)
    logger.info(f"Pipeline complete. {len(scorecards)}/{n} candidates scored.")

    return jd, scorecards


def apply_override(
    scorecards: list[CandidateScorecard],
    candidate_name: str,
    new_total: float,
    reason: str,
    overridden_by: str = "HR Manager",
) -> list[CandidateScorecard]:
    """
    Apply a human override to a candidate's score and re-rank.

    Args:
        scorecards: Current ranked list.
        candidate_name: Name of candidate to override.
        new_total: New weighted total score (0–10).
        reason: HR's reason for the override.
        overridden_by: Name/role of the HR person making the change.

    Returns:
        Re-sorted scorecards with override logged.
    """
    for sc in scorecards:
        if sc.candidate_name == candidate_name:
            sc.weighted_total = round(new_total, 2)
            sc.override_applied = True
            sc.override_reason = reason
            sc.override_by = overridden_by
            # Re-derive recommendation
            if new_total >= 7.0:
                sc.recommendation = "hire"
            elif new_total >= 5.0:
                sc.recommendation = "maybe"
            else:
                sc.recommendation = "no-hire"
            break

    scorecards.sort(key=lambda s: s.weighted_total, reverse=True)
    return scorecards
