"""
utils/extractor.py — Extract raw text from PDF and DOCX files.

Security note: We extract only text (no macros, no embedded scripts).
File size is capped to prevent memory exhaustion attacks.
"""

import re
import pdfplumber
import docx
from pathlib import Path

MAX_FILE_SIZE_MB = 10


def _sanitize_text(text: str) -> str:
    """
    Remove common prompt injection patterns and normalize whitespace.
    
    Prompt injection defence: strips sequences like 'Ignore previous instructions'
    or embedded system-prompt lookalikes before sending to the LLM.
    """
    # Remove excessive whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)

    # Strip obvious prompt injection attempts (case-insensitive)
    injection_patterns = [
        r'ignore\s+(all\s+)?(previous|prior|above)\s+instructions?',
        r'you\s+are\s+now\s+a',
        r'forget\s+(everything|all)',
        r'system\s*:\s*',
        r'<\s*system\s*>',
        r'\[INST\]',
        r'###\s*Instruction',
    ]
    for pattern in injection_patterns:
        text = re.sub(pattern, '[REDACTED]', text, flags=re.IGNORECASE)

    return text.strip()


def extract_text_from_pdf(file_path: str) -> str:
    """Extract and sanitize text from a PDF file."""
    path = Path(file_path)
    if path.stat().st_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"File {path.name} exceeds {MAX_FILE_SIZE_MB}MB limit.")

    pages = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages.append(text)

    raw = "\n\n".join(pages)
    return _sanitize_text(raw)


def extract_text_from_docx(file_path: str) -> str:
    """Extract and sanitize text from a DOCX file."""
    path = Path(file_path)
    if path.stat().st_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"File {path.name} exceeds {MAX_FILE_SIZE_MB}MB limit.")

    doc = docx.Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    raw = "\n".join(paragraphs)
    return _sanitize_text(raw)


def extract_text_from_json(file_path: str) -> str:
    """Extract text from a LinkedIn exported JSON file."""
    path = Path(file_path)
    if path.stat().st_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"File {path.name} exceeds {MAX_FILE_SIZE_MB}MB limit.")
        
    import json
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    # Convert JSON to a formatted text representation for the LLM
    text_lines = []
    text_lines.append("LINKEDIN PROFILE EXPORT")
    
    if isinstance(data, dict):
        for k, v in data.items():
            text_lines.append(f"{k.upper()}:\n{json.dumps(v, indent=2)}")
    elif isinstance(data, list):
        for item in data:
            text_lines.append(json.dumps(item, indent=2))
            
    raw = "\n\n".join(text_lines)
    return _sanitize_text(raw)

def extract_text(file_path: str) -> str:
    """Auto-detect file type and extract text."""
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in (".docx", ".doc"):
        return extract_text_from_docx(file_path)
    elif ext == ".json":
        return extract_text_from_json(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use PDF, DOCX, or JSON.")
